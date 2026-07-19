import { useEffect, useRef, useState } from 'react';
import { useAuth } from '../../auth/AuthContext';

const WARNING_AFTER_MS = 5 * 60 * 1000;
const LOGOUT_AFTER_WARNING_MS = 5 * 60 * 1000;
const ACTIVITY_EVENTS = ['mousemove', 'mousedown', 'keydown', 'wheel', 'touchstart'] as const;

/**
 * Cierra la sesión por inactividad, sin importar el rol: a los 5 min sin
 * actividad muestra este aviso (fondo borroso); si sigue sin haber
 * actividad 5 min más, cierra la sesión. Cualquier movimiento de mouse o
 * tecla en cualquier momento lo reinicia.
 */
export function IdleTimeoutOverlay() {
  const { logout } = useAuth();
  const [warning, setWarning] = useState(false);
  const warningTimer = useRef<ReturnType<typeof setTimeout>>();
  const logoutTimer = useRef<ReturnType<typeof setTimeout>>();

  useEffect(() => {
    function clearTimers() {
      clearTimeout(warningTimer.current);
      clearTimeout(logoutTimer.current);
    }

    function scheduleTimers() {
      clearTimers();
      warningTimer.current = setTimeout(() => setWarning(true), WARNING_AFTER_MS);
      logoutTimer.current = setTimeout(logout, WARNING_AFTER_MS + LOGOUT_AFTER_WARNING_MS);
    }

    function onActivity() {
      setWarning(false);
      scheduleTimers();
    }

    scheduleTimers();
    ACTIVITY_EVENTS.forEach((event) => window.addEventListener(event, onActivity));
    return () => {
      clearTimers();
      ACTIVITY_EVENTS.forEach((event) => window.removeEventListener(event, onActivity));
    };
  }, [logout]);

  if (!warning) return null;

  return (
    <div className="fixed inset-0 z-[80] flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-[var(--rc-blur)]">
      <div className="w-full max-w-sm rounded-xl bg-white p-6 text-center shadow-xl">
        <h2 className="text-lg font-semibold text-slate-800">¿Sigues ahí?</h2>
        <p className="mt-2 text-sm text-slate-500">
          Por seguridad, tu sesión se cerrará en unos minutos por inactividad. Mueve el mouse o
          presiona una tecla para seguir conectado.
        </p>
      </div>
    </div>
  );
}
