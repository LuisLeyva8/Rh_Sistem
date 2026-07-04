import { useEffect, useState } from 'react';
import { authEvents } from '../../auth/authEvents';
import { LoginForm } from '../../auth/LoginForm';

/**
 * Escucha `session-expired` (refresh fallido o 401 del API) y bloquea la UI
 * con un login inline en lugar de redirigir a media acción.
 */
export function SessionExpiredOverlay() {
  const [expired, setExpired] = useState(false);

  useEffect(() => authEvents.on('session-expired', () => setExpired(true)), []);

  if (!expired) return null;

  return (
    <div className="fixed inset-0 z-[70] flex items-center justify-center bg-slate-900/60 p-4">
      <div className="w-full max-w-sm rounded-xl bg-white p-6 shadow-xl">
        <h2 className="text-center text-lg font-semibold text-slate-800">Tu sesión expiró</h2>
        <p className="mt-2 mb-4 text-center text-sm text-slate-500">
          Por seguridad cerramos tu sesión tras un periodo de inactividad. Vuelve a iniciar sesión
          para continuar donde te quedaste.
        </p>
        <LoginForm submitLabel="Iniciar sesión de nuevo" onSuccess={() => setExpired(false)} />
      </div>
    </div>
  );
}
