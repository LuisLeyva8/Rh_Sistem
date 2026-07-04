import { Navigate } from 'react-router-dom';
import { useCurrentUser } from '../../auth/AuthContext';

/** Raíz de la app: redirige según el rol primario del usuario. */
export function HomePage() {
  const { role } = useCurrentUser();

  if (role === 'super_admin') return <Navigate to="/admin/tenants" replace />;
  if (role === 'interviewer') return <Navigate to="/my-interviews" replace />;
  if (role === 'tenant_admin' || role === 'rh') return <Navigate to="/dashboard" replace />;

  return <Navigate to="/forbidden" replace />;
}
