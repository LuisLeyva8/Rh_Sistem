/** Roles internos según el enum `Role` del backend. */
export const APP_ROLES = ['super_admin', 'tenant_admin', 'rh', 'interviewer'] as const;

export type AppRole = (typeof APP_ROLES)[number];

/** Precedencia para derivar el rol primario cuando el token trae varios. */
const ROLE_PRECEDENCE: AppRole[] = ['super_admin', 'tenant_admin', 'rh', 'interviewer'];

export const ROLE_LABELS: Record<AppRole, string> = {
  super_admin: 'Super Administrador',
  tenant_admin: 'Administrador de Empresa',
  rh: 'Recursos Humanos',
  interviewer: 'Entrevistador',
};

export function isAppRole(value: string): value is AppRole {
  return (APP_ROLES as readonly string[]).includes(value);
}

/** Rol primario del usuario (el token de Keycloak trae también roles técnicos del realm). */
export function primaryRole(roles: string[]): AppRole | null {
  return ROLE_PRECEDENCE.find((role) => roles.includes(role)) ?? null;
}
