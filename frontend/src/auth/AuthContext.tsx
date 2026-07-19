import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { authEvents } from './authEvents';
import { keycloak, logout as logoutSession } from './keycloak';
import { primaryRole, type AppRole } from './roles';

export interface AuthUser {
  sub: string;
  username?: string;
  email?: string;
  fullName?: string;
  roles: string[];
  role: AppRole | null;
  tenantId: string | null;
}

interface AuthContextValue {
  user: AuthUser | null;
  hasRole: (...roles: string[]) => boolean;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

interface RhTokenParsed {
  sub?: string;
  preferred_username?: string;
  email?: string;
  name?: string;
  tenant_id?: string;
  realm_access?: { roles: string[] };
}

function parseUser(): AuthUser | null {
  const parsed = keycloak.tokenParsed as RhTokenParsed | undefined;
  if (!keycloak.authenticated || !parsed?.sub) return null;

  const roles = parsed.realm_access?.roles ?? [];
  return {
    sub: parsed.sub,
    username: parsed.preferred_username,
    email: parsed.email,
    fullName: parsed.name,
    roles,
    role: primaryRole(roles),
    tenantId: parsed.tenant_id ?? null,
  };
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(parseUser);

  // Los claims no cambian en un refresh normal, pero re-parseamos por robustez.
  useEffect(() => authEvents.on('session-refreshed', () => setUser(parseUser())), []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      hasRole: (...roles) => roles.some((role) => user?.roles.includes(role) ?? false),
      logout: () => void logoutSession().then(() => window.location.assign('/login')),
    }),
    [user],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth debe usarse dentro de <AuthProvider>');
  return context;
}

/** Identidad simplificada para la UI: rol primario, tenant, nombre y correo. */
export function useCurrentUser() {
  const { user } = useAuth();
  return {
    role: user?.role ?? null,
    tenantId: user?.tenantId ?? null,
    name: user?.fullName ?? user?.username ?? '',
    email: user?.email ?? '',
  };
}
