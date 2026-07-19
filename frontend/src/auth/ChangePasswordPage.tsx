import { ChangePasswordForm } from './ChangePasswordForm';
import { logout } from './keycloak';

interface ChangePasswordPageProps {
  onSuccess: () => void;
}

/** Pantalla forzada cuando el perfil tiene must_change_password=true; bloquea el resto de la app. */
export function ChangePasswordPage({ onSuccess }: ChangePasswordPageProps) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-100 px-4">
      <div className="w-full max-w-sm">
        <div className="mb-6 text-center">
          <span className="text-2xl font-bold text-slate-800">
            RH<span className="text-indigo-600">·</span>Talent.net
          </span>
          <p className="mt-1 text-sm text-slate-500">Debes cambiar tu contraseña para continuar</p>
        </div>
        <div className="rounded-xl bg-white p-6 shadow-xl">
          <ChangePasswordForm onSuccess={onSuccess} />
          <button
            type="button"
            onClick={() => void logout().then(() => window.location.assign('/login'))}
            className="mt-4 w-full text-center text-sm text-slate-500 hover:text-slate-700"
          >
            Cancelar y cerrar sesión
          </button>
        </div>
      </div>
    </div>
  );
}
