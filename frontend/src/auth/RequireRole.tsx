import type { ReactNode } from 'react';
import { Navigate } from 'react-router-dom';
import { useAuth } from './AuthContext';

interface RequireRoleProps {
  children: ReactNode;
  /** Si se indica, exige al menos uno de estos roles. */
  roles?: string[];
}

/** Guard de ruta: sin sesión no renderiza; sin rol requerido redirige a /forbidden. */
export function RequireRole({ children, roles }: RequireRoleProps) {
  const { user, hasRole } = useAuth();

  // init con login-required garantiza sesión; esto cubre estados transitorios.
  if (!user) return null;

  if (roles && roles.length > 0 && !hasRole(...roles)) {
    return <Navigate to="/forbidden" replace />;
  }

  return <>{children}</>;
}
