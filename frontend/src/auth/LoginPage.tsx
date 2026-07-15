import { LoginForm } from './LoginForm';

interface LoginPageProps {
  onSuccess: () => void;
}

/** Pantalla de login propia de la app interna (sin redirigir a Keycloak). */
export function LoginPage({ onSuccess }: LoginPageProps) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-100 px-4">
      <div className="w-full max-w-sm">
        <div className="mb-6 text-center">
          <img src="/logo.png" alt="RH-Talent.net" className="mx-auto mb-2 h-14 w-14" />
          <span className="text-2xl font-bold text-slate-800">
            RH<span className="text-indigo-600">·</span>Talent.net
          </span>
          <p className="mt-1 text-sm text-slate-500">Inicia sesión para continuar</p>
        </div>
        <div className="rounded-xl bg-white p-6 shadow-xl">
          <LoginForm onSuccess={onSuccess} />
        </div>
      </div>
    </div>
  );
}
