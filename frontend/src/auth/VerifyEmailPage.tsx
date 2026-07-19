import { useEffect, useState } from 'react';

type Status = 'verifying' | 'success' | 'error';

/**
 * Pantalla pública (sin Keycloak): canjea el token del enlace de
 * verificación que recibió el usuario por correo al ser dado de alta.
 * Usa `fetch` directo, no el cliente `api` (ese exige un token de Keycloak
 * vigente, que aquí todavía no existe).
 */
export function VerifyEmailPage() {
  const [status, setStatus] = useState<Status>('verifying');
  const [message, setMessage] = useState('');

  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get('token');
    if (!token) {
      setStatus('error');
      setMessage('Enlace inválido: falta el token de verificación.');
      return;
    }

    const baseUrl = (import.meta.env.VITE_API_URL ?? '').replace(/\/$/, '');
    fetch(`${baseUrl}/api/v1/users/verify-email`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ token }),
    })
      .then(async (response) => {
        if (!response.ok) {
          const body = (await response.json().catch(() => null)) as
            | { error?: { message?: string } }
            | null;
          throw new Error(body?.error?.message ?? 'No se pudo verificar el correo');
        }
        setStatus('success');
      })
      .catch((error: unknown) => {
        setStatus('error');
        setMessage(error instanceof Error ? error.message : 'No se pudo verificar el correo');
      });
  }, []);

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-100 px-4">
      <div className="w-full max-w-sm">
        <div className="mb-6 text-center">
          <img src="/logo.png" alt="RH-Talent.net" className="mx-auto mb-2 h-14 w-14" />
          <span className="text-2xl font-bold text-slate-800">
            RH<span className="text-indigo-600">·</span>Talent.net
          </span>
        </div>
        <div className="rounded-xl bg-white p-6 text-center shadow-xl">
          {status === 'verifying' && (
            <p className="text-sm text-slate-500">Verificando tu correo…</p>
          )}
          {status === 'success' && (
            <>
              <p className="text-lg font-semibold text-emerald-600">¡Correo verificado!</p>
              <p className="mt-2 text-sm text-slate-500">
                Ya puedes iniciar sesión con tu cuenta.
              </p>
              <a
                href="/"
                className="mt-4 inline-block text-sm font-medium text-indigo-600 hover:text-indigo-700"
              >
                Ir a iniciar sesión
              </a>
            </>
          )}
          {status === 'error' && (
            <>
              <p className="text-lg font-semibold text-red-600">No se pudo verificar</p>
              <p className="mt-2 text-sm text-slate-500">{message}</p>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
