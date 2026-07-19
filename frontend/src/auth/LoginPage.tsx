import { LoginForm } from './LoginForm';

interface LoginPageProps {
  onSuccess: () => void;
}

/**
 * Pantalla de login propia de la app interna (sin redirigir a Keycloak).
 * Mismo encabezado que el sitio público (`PublicLayout`) para que se sienta
 * parte del mismo sitio, no una pantalla aislada — y con salida real a la
 * landing: esta pantalla no corre dentro de <RouterProvider> (se muestra
 * antes de que exista sesión, ver main.tsx), y '/' vive en el router del
 * sitio público (otra instancia de React Router) — por eso <a> normal y no
 * <Link>, igual que en PublicLayout.
 */
export function LoginPage({ onSuccess }: LoginPageProps) {
  return (
    <div className="flex min-h-screen flex-col bg-gradient-to-b from-indigo-50 to-white">
      <header className="border-b border-slate-200 bg-white/80 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
          <a href="/" className="flex items-center gap-2 text-xl font-bold text-slate-900">
            <img src="/logo.png" alt="" className="h-8 w-8" />
            RH<span className="text-indigo-600">·</span>Talent.net
          </a>
          <a href="/" className="text-sm font-medium text-slate-600 hover:text-slate-900">
            ← Volver al inicio
          </a>
        </div>
      </header>

      <div className="flex flex-1 items-center justify-center px-4 py-12">
        <div className="w-full max-w-sm">
          <div className="mb-6 text-center">
            <img src="/logo.png" alt="RH-Talent.net" className="mx-auto mb-2 h-14 w-14" />
            <p className="text-sm text-slate-500">Inicia sesión para continuar</p>
          </div>
          <div className="rounded-xl bg-white p-6 shadow-xl">
            <LoginForm onSuccess={onSuccess} />
          </div>
        </div>
      </div>
    </div>
  );
}
