import { createContext, useContext, useMemo, type ReactNode } from 'react';
import { keycloak } from './keycloak';

export interface AuthUser {
  sub: string;
  username?: string;
  email?: string;
  fullName?: string;
  roles: string[];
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

  return {
    sub: parsed.sub,
    username: parsed.preferred_username,
    email: parsed.email,
    fullName: parsed.name,
    roles: parsed.realm_access?.roles ?? [],
    tenantId: parsed.tenant_id ?? null,
  };
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const value = useMemo<AuthContextValue>(() => {
    const user = parseUser();
    return {
      user,
      hasRole: (...roles) => roles.some((role) => user?.roles.includes(role) ?? false),
      logout: () => keycloak.logout({ redirectUri: window.location.origin }),
    };
  }, []);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth debe usarse dentro de <AuthProvider>');
  return context;
}
