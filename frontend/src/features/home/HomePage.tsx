import { useQuery } from '@tanstack/react-query';
import { fetchMe } from '../../api/endpoints/users';
import { useAuth } from '../../auth/AuthContext';

const ROLE_LABELS: Record<string, string> = {
  super_admin: 'Super Administrador',
  tenant_admin: 'Administrador de Empresa',
  rh: 'Recursos Humanos',
  interviewer: 'Entrevistador',
};

export function HomePage() {
  const { logout } = useAuth();
  const { data: me, isLoading, isError } = useQuery({ queryKey: ['me'], queryFn: fetchMe });

  return (
    <main className="min-h-screen bg-slate-100 flex items-center justify-center p-4">
      <div className="w-full max-w-lg rounded-xl bg-white shadow-lg p-8">
        <div className="flex items-center justify-between mb-6">
          <h1 className="text-2xl font-bold text-slate-800">RH-Connect</h1>
          <button
            onClick={logout}
            className="rounded-md bg-slate-800 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700"
          >
            Cerrar sesión
          </button>
        </div>

        {isLoading && <p className="text-slate-500">Cargando perfil…</p>}
        {isError && (
          <p className="text-red-600">
            No se pudo obtener el perfil desde el API. Verifica que el backend esté activo.
          </p>
        )}

        {me && (
          <dl className="space-y-3 text-sm">
            <div>
              <dt className="font-medium text-slate-500">Usuario</dt>
              <dd className="text-slate-800">{me.username ?? '—'}</dd>
            </div>
            <div>
              <dt className="font-medium text-slate-500">Nombre</dt>
              <dd className="text-slate-800">{me.full_name ?? '—'}</dd>
            </div>
            <div>
              <dt className="font-medium text-slate-500">Correo</dt>
              <dd className="text-slate-800">{me.email ?? '—'}</dd>
            </div>
            <div>
              <dt className="font-medium text-slate-500">Roles</dt>
              <dd className="flex flex-wrap gap-2 mt-1">
                {me.roles.map((role) => (
                  <span
                    key={role}
                    className="rounded-full bg-indigo-100 px-3 py-1 text-xs font-medium text-indigo-700"
                  >
                    {ROLE_LABELS[role] ?? role}
                  </span>
                ))}
              </dd>
            </div>
            <div>
              <dt className="font-medium text-slate-500">Empresa (tenant)</dt>
              <dd className="font-mono text-xs text-slate-800">
                {me.tenant_id ?? 'Plataforma (sin tenant)'}
              </dd>
            </div>
          </dl>
        )}
      </div>
    </main>
  );
}
