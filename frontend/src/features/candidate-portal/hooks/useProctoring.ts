import { useEffect, useRef } from 'react';
import { portalApi } from '../../../api/portalClient';
import type { ProctoringEventType, ReportEventsRequest, SessionStartResponse } from '../../../api/types';

const THROTTLE_MS = 4000;

/**
 * Supervisión básica del examen técnico: detecta cambio de pestaña, pérdida de
 * foco, salida de pantalla completa y pegado de texto. No hay captura de
 * cámara/rostro (face_missing/multiple_faces) ni subida de evidencia (screenshot)
 * en esta fase — requieren acceso a cámara y un mecanismo de captura, fuera de
 * alcance de esta sesión.
 */
export function useProctoring(enabled: boolean) {
  const lastSentAt = useRef<Partial<Record<ProctoringEventType, number>>>({});

  useEffect(() => {
    if (!enabled) return;

    portalApi.post<SessionStartResponse>('/api/v1/candidate-portal/proctoring/start').catch(() => {
      // Sesión de proctoring es best-effort: si falla, el examen continúa igual.
    });

    const report = (eventType: ProctoringEventType) => {
      const now = Date.now();
      const last = lastSentAt.current[eventType] ?? 0;
      if (now - last < THROTTLE_MS) return;
      lastSentAt.current[eventType] = now;
      const payload: ReportEventsRequest = { events: [eventType] };
      portalApi.post('/api/v1/candidate-portal/proctoring/events', payload).catch(() => {});
    };

    const onVisibilityChange = () => {
      if (document.hidden) report('tab_switch');
    };
    const onBlur = () => report('window_blur');
    const onFullscreenChange = () => {
      if (!document.fullscreenElement) report('fullscreen_exit');
    };
    const onPaste = () => report('paste');

    document.addEventListener('visibilitychange', onVisibilityChange);
    window.addEventListener('blur', onBlur);
    document.addEventListener('fullscreenchange', onFullscreenChange);
    document.addEventListener('paste', onPaste);

    return () => {
      document.removeEventListener('visibilitychange', onVisibilityChange);
      window.removeEventListener('blur', onBlur);
      document.removeEventListener('fullscreenchange', onFullscreenChange);
      document.removeEventListener('paste', onPaste);
    };
  }, [enabled]);
}

export function requestFullscreen(): void {
  document.documentElement.requestFullscreen?.().catch(() => {});
}
