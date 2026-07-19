import { useEffect, useRef } from 'react';
import { portalApi } from '../../../api/portalClient';
import type { EventRead, ProctoringEventType } from '../../../api/types';

/**
 * Captura video/audio continuo del candidato durante el examen/prueba:
 * - Graba con MediaRecorder por pedazos (timeslice) y los sube apenas se
 *   producen — si la pestaña se cierra a medio examen, lo ya grabado no se
 *   pierde (no se espera a tener un solo archivo final).
 * - Detección facial (MediaPipe, en el propio navegador): rostro ausente
 *   sostenido → `face_missing`; más de un rostro → `multiple_faces`.
 * - VAD de audio (energía RMS vía Web Audio API): sonido sostenido sobre
 *   umbral → `voice_detected`. Es una heurística, no diferencia voces
 *   reales — el backend ya trata toda señal del cliente como no confiable.
 * Requiere que `stream` ya tenga permiso concedido (lo obtiene
 * `DeviceCheckGate` antes de habilitar "Comenzar").
 */
const CHUNK_MS = 5000;
const FACE_CHECK_INTERVAL_MS = 2000;
const FACE_MISSING_STREAK = 3;
const AUDIO_POLL_MS = 500;
const AUDIO_STREAK = 3;
const AUDIO_RMS_THRESHOLD = 0.06;
const DEFAULT_THROTTLE_MS = 4000;
const THROTTLE_MS: Partial<Record<ProctoringEventType, number>> = {
  face_missing: 15000,
  multiple_faces: 15000,
  voice_detected: 10000,
};
// Debe coincidir con la versión instalada de @mediapipe/tasks-vision
// (el WASM del CDN y el API JS del paquete deben ser la misma versión).
const MEDIAPIPE_VERSION = '0.10.35';

const MIME_TYPE_CANDIDATES = ['video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm'];

/**
 * `isTypeSupported()` no garantiza que `.start()` no falle (algunos
 * navegadores/dispositivos anuncian soporte de un codec que luego rechazan
 * al grabar) — se prueba cada candidato de verdad (construir + iniciar) y
 * se cae al siguiente en vez de asumir.
 */
function startRecorder(
  stream: MediaStream,
  onChunk: (event: BlobEvent) => void,
  onError: (reason: string) => void,
): MediaRecorder | null {
  for (const mimeType of MIME_TYPE_CANDIDATES) {
    if (!window.MediaRecorder?.isTypeSupported?.(mimeType)) continue;
    try {
      const recorder = new MediaRecorder(stream, { mimeType });
      recorder.ondataavailable = onChunk;
      recorder.onerror = (event) => {
        const error = (event as unknown as { error?: DOMException }).error;
        console.error('MediaRecorder error', error);
        onError(`media_recorder_error:${error?.name ?? 'unknown'}`);
      };
      recorder.start(CHUNK_MS);
      return recorder;
    } catch (error) {
      console.error('MediaRecorder start failed', mimeType, error);
      continue;
    }
  }
  return null;
}

export function useProctoringMedia(enabled: boolean, stream: MediaStream | null) {
  const lastSentAt = useRef<Partial<Record<ProctoringEventType, number>>>({});

  useEffect(() => {
    if (!enabled || !stream) return;

    const shouldReport = (eventType: ProctoringEventType) => {
      const now = Date.now();
      const throttle = THROTTLE_MS[eventType] ?? DEFAULT_THROTTLE_MS;
      const last = lastSentAt.current[eventType] ?? 0;
      if (now - last < throttle) return false;
      lastSentAt.current[eventType] = now;
      return true;
    };

    const report = (eventType: ProctoringEventType, details?: Record<string, unknown>) => {
      if (!shouldReport(eventType)) return;
      portalApi
        .post('/api/v1/candidate-portal/proctoring/events', { events: [eventType], details })
        .catch(() => {});
    };

    // "Múltiples rostros" es lo bastante delicado (puede sacar a un
    // candidato inocente) como para pedirle al backend una segunda
    // opinión — se manda una captura como evidencia; el worker corre un
    // modelo de visión sobre ella y corrige la severidad si el detector
    // del navegador se equivocó (reflejo, foto de fondo, etc.).
    const reportMultipleFacesWithEvidence = (videoEl: HTMLVideoElement) => {
      if (!shouldReport('multiple_faces')) return;
      (async () => {
        try {
          const { data } = await portalApi.post<EventRead[]>(
            '/api/v1/candidate-portal/proctoring/events',
            { events: ['multiple_faces'] },
          );
          const eventId = data[0]?.id;
          if (!eventId) return;
          const canvas = document.createElement('canvas');
          canvas.width = videoEl.videoWidth || 320;
          canvas.height = videoEl.videoHeight || 240;
          const ctx = canvas.getContext('2d');
          if (!ctx) return;
          ctx.drawImage(videoEl, 0, 0, canvas.width, canvas.height);
          canvas.toBlob(
            (blob) => {
              if (!blob) return;
              const formData = new FormData();
              formData.append('file', blob, 'frame.jpg');
              portalApi
                .post(`/api/v1/candidate-portal/proctoring/events/${eventId}/evidence`, formData)
                .catch(() => {});
            },
            'image/jpeg',
            0.85,
          );
        } catch {
          // Best-effort: si falla, el evento ya quedó reportado sin evidencia.
        }
      })();
    };

    let cancelled = false;
    let recorder: MediaRecorder | null = null;
    let faceTimer: number | undefined;
    let audioTimer: number | undefined;
    let audioContext: AudioContext | undefined;
    let detachedVideo: HTMLVideoElement | undefined;

    const videoTrack = stream.getVideoTracks()[0];
    if (videoTrack) {
      videoTrack.onended = () => report('camera_lost');
    }

    // --- Grabación por streaming (chunks subidos en vivo) ---
    const recordingId = crypto.randomUUID();
    let sequenceNumber = 0;
    let gotChunk = false;
    let uploadFailed = false;
    recorder = startRecorder(
      stream,
      (event) => {
        gotChunk = true;
        if (!event.data || event.data.size === 0) return;
        const formData = new FormData();
        formData.append('recording_id', recordingId);
        formData.append('sequence_number', String(sequenceNumber));
        formData.append('file', event.data, `${sequenceNumber}.webm`);
        sequenceNumber += 1;
        // Sin header explícito: el navegador arma el boundary del
        // multipart solo — fijarlo a mano (aunque sea al mismo valor)
        // se lo pisa y el body queda sin boundary (400 en el backend).
        portalApi
          .post('/api/v1/candidate-portal/proctoring/events/video-segments', formData)
          .catch((error) => {
            // Best-effort: si falla la subida de un pedazo, el examen sigue,
            // pero se reporta una vez para poder diagnosticarlo después.
            console.error('video-segment upload failed', error);
            if (!uploadFailed) {
              uploadFailed = true;
              report('other', {
                reason: 'video_upload_failed',
                status: error?.response?.status,
                body: error?.response?.data,
              });
            }
          });
      },
      (reason) => report('other', { reason }),
    );
    if (!recorder) {
      report('other', { reason: 'video_unsupported' });
    } else {
      // Si el MediaRecorder "arrancó" pero nunca entrega datos (encoder
      // caído en silencio, driver de cámara raro), es indistinguible de un
      // éxito hasta que se agota el primer timeslice — se avisa una vez.
      window.setTimeout(() => {
        if (!cancelled && !gotChunk) report('other', { reason: 'video_no_chunks' });
      }, CHUNK_MS * 2);
    }

    // --- Detección facial (MediaPipe Face Detector, corre en el navegador) ---
    let faceMissingStreak = 0;
    (async () => {
      const { FaceDetector, FilesetResolver } = await import('@mediapipe/tasks-vision');
      if (cancelled) return;
      const videoEl = document.createElement('video');
      videoEl.srcObject = stream;
      videoEl.muted = true;
      videoEl.playsInline = true;
      await videoEl.play().catch(() => {});
      detachedVideo = videoEl;

      const vision = await FilesetResolver.forVisionTasks(
        `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${MEDIAPIPE_VERSION}/wasm`,
      );
      if (cancelled) return;
      const detector = await FaceDetector.createFromOptions(vision, {
        baseOptions: {
          modelAssetPath:
            'https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/float16/1/blaze_face_short_range.tflite',
        },
        runningMode: 'VIDEO',
      });
      if (cancelled) {
        detector.close();
        return;
      }
      faceTimer = window.setInterval(() => {
        if (videoEl.readyState < 2) return;
        const result = detector.detectForVideo(videoEl, performance.now());
        const faces = result.detections.length;
        if (faces === 0) {
          faceMissingStreak += 1;
          if (faceMissingStreak >= FACE_MISSING_STREAK) report('face_missing');
        } else {
          faceMissingStreak = 0;
          if (faces > 1) reportMultipleFacesWithEvidence(videoEl);
        }
      }, FACE_CHECK_INTERVAL_MS);
    })().catch(() => {
      // Sin detección facial disponible (red, WASM, etc.): el resto del
      // proctoring (grabación, audio, eventos del DOM) sigue funcionando.
    });

    // --- VAD de audio (energía RMS) ---
    let audioStreak = 0;
    try {
      audioContext = new AudioContext();
      // Política de autoplay: el AudioContext arranca "suspended" si el
      // navegador no lo asocia a un gesto del usuario — sin resume() el
      // analyser nunca procesa audio real (RMS siempre da ~0, no detecta
      // nada nunca, no es solo insensible).
      if (audioContext.state !== 'running') {
        void audioContext.resume().catch(() => {});
      }
      const source = audioContext.createMediaStreamSource(stream);
      const analyser = audioContext.createAnalyser();
      analyser.fftSize = 2048;
      source.connect(analyser);
      const buffer = new Float32Array(analyser.fftSize);
      audioTimer = window.setInterval(() => {
        if (audioContext && audioContext.state !== 'running') {
          void audioContext.resume().catch(() => {});
        }
        analyser.getFloatTimeDomainData(buffer);
        let sumSquares = 0;
        for (let i = 0; i < buffer.length; i += 1) {
          const value = buffer[i] ?? 0;
          sumSquares += value * value;
        }
        const rms = Math.sqrt(sumSquares / buffer.length);
        if (rms > AUDIO_RMS_THRESHOLD) {
          audioStreak += 1;
          if (audioStreak >= AUDIO_STREAK) report('voice_detected');
        } else {
          audioStreak = 0;
        }
      }, AUDIO_POLL_MS);
      window.setTimeout(() => {
        if (!cancelled && audioContext && audioContext.state !== 'running') {
          report('other', { reason: 'audio_context_suspended', state: audioContext.state });
        }
      }, 8000);
    } catch {
      // Sin AudioContext disponible: el resto del proctoring sigue igual.
    }

    return () => {
      cancelled = true;
      if (faceTimer) window.clearInterval(faceTimer);
      if (audioTimer) window.clearInterval(audioTimer);
      audioContext?.close().catch(() => {});
      detachedVideo?.pause();
      if (recorder && recorder.state !== 'inactive') recorder.stop();
      stream.getTracks().forEach((track) => track.stop());
    };
  }, [enabled, stream]);
}
