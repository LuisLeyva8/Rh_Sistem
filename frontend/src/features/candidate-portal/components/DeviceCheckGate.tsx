import { Camera, Loader2 } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { Button } from '../../../shared/components/Button';

type GateState = 'requesting' | 'granted' | 'denied';

interface DeviceCheckGateProps {
  /** Se llama una vez, apenas se concede acceso a cámara/micrófono. */
  onStreamReady: (stream: MediaStream) => void;
  /** Contenido que solo se muestra una vez concedido el permiso (ej. el botón "Comenzar"). */
  children: ReactNode;
}

/**
 * Bloquea el inicio del examen/prueba hasta que el candidato conceda cámara
 * y micrófono. Mantiene el stream vivo (no lo detiene al desmontarse): la
 * grabación/detección lo sigue usando durante todo el examen.
 */
export function DeviceCheckGate({ onStreamReady, children }: DeviceCheckGateProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [state, setState] = useState<GateState>('requesting');

  const requestAccess = useCallback(async () => {
    setState('requesting');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 480 }, height: { ideal: 360 }, frameRate: { ideal: 15 } },
        audio: true,
      });
      if (videoRef.current) videoRef.current.srcObject = stream;
      setState('granted');
      onStreamReady(stream);
    } catch {
      setState('denied');
    }
  }, [onStreamReady]);

  useEffect(() => {
    requestAccess();
    // No se detiene el stream en el cleanup: sigue vivo para la grabación
    // durante el examen (lo detiene useProctoringMedia al terminar).
  }, [requestAccess]);

  if (state === 'granted') {
    return (
      <div className="space-y-3">
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-center text-xs text-emerald-700">
          Cámara y micrófono activos: se grabará video y audio durante toda la aplicación, para
          verificar que seas tú quien responde.
        </div>
        <video
          ref={videoRef}
          muted
          autoPlay
          playsInline
          className="mx-auto h-32 w-40 rounded-md object-cover"
        />
        {children}
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-amber-200 bg-amber-50 p-5 text-center">
      {state === 'denied' ? (
        <Camera className="mx-auto h-6 w-6 text-amber-600" aria-hidden />
      ) : (
        <Loader2 className="mx-auto h-6 w-6 animate-spin text-amber-600" aria-hidden />
      )}
      <p className="mt-2 text-sm text-amber-800">
        {state === 'denied'
          ? 'Necesitamos acceso a tu cámara y micrófono para continuar. Sin ellos no es posible iniciar.'
          : 'Solicitando acceso a tu cámara y micrófono…'}
      </p>
      {state === 'denied' && (
        <Button className="mt-3" onClick={requestAccess}>
          Reintentar
        </Button>
      )}
    </div>
  );
}
