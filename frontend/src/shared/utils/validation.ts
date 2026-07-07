// Espejo del regex de `UserUpdate.email` en el backend (backend/app/modules/users/schemas.py):
// más permisivo que RFC estricto, pero exige forma "x@y.z".
export const EMAIL_PATTERN = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export function isValidEmail(value: string): boolean {
  return EMAIL_PATTERN.test(value.trim());
}

export function emailError(value: string): string | undefined {
  if (!value.trim()) return undefined;
  return isValidEmail(value) ? undefined : 'Correo inválido';
}

export function maxLengthError(value: string, max: number, label = 'Este campo'): string | undefined {
  return value.length > max ? `${label} debe tener máximo ${max} caracteres` : undefined;
}

// Espejo de `TemplateCreate.code` en el backend (backend/app/modules/messaging/schemas.py):
// minúsculas, dígitos, guion y guion bajo.
export const SLUG_PATTERN = /^[a-z0-9_-]+$/;

export function slugError(value: string, label = 'Este campo'): string | undefined {
  if (!value) return undefined;
  return SLUG_PATTERN.test(value) ? undefined : `${label} solo puede tener minúsculas, números, "_" y "-"`;
}

// Espejo de `HEX_COLOR_PATTERN` en el backend (backend/app/modules/tenants/schemas.py).
export const HEX_COLOR_PATTERN = /^#[0-9A-Fa-f]{6}$/;

export function hexColorError(value: string, label = 'Este campo'): string | undefined {
  if (!value) return undefined;
  return HEX_COLOR_PATTERN.test(value) ? undefined : `${label} debe ser un color hex, ej. #4F46E5`;
}
