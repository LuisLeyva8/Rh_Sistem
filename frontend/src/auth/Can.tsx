import type { ReactNode } from 'react';
import { useAuth } from './AuthContext';

interface CanProps {
  /** Roles que pueden ver el contenido (al menos uno). */
  roles: string[];
  children: ReactNode;
  /** Qué renderizar si no tiene permiso (por defecto, nada). */
  fallback?: ReactNode;
}

/** Oculta/muestra elementos puntuales según rol (botones, secciones). */
export function Can({ roles, children, fallback = null }: CanProps) {
  const { hasRole } = useAuth();
  return <>{hasRole(...roles) ? children : fallback}</>;
}
