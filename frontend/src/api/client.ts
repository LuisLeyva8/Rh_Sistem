import axios from 'axios';
import { authEvents } from '../auth/authEvents';
import { getFreshToken } from '../auth/keycloak';

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL,
});

api.interceptors.request.use(async (config) => {
  const token = await getFreshToken();
  config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// 401 tras refresh exitoso = sesión inválida del lado del servidor.
api.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (axios.isAxiosError(error) && error.response?.status === 401) {
      authEvents.emit('session-expired');
    }
    return Promise.reject(error);
  },
);

// Nombres de campo legibles para componer "Correo: ..." en vez de "email: ...".
const FIELD_LABELS: Record<string, string> = {
  email: 'Correo',
  full_name: 'Nombre completo',
  legal_name: 'Razón social',
  name: 'Nombre',
  phone: 'Teléfono',
  role: 'Rol',
  status: 'Estado',
  password: 'Contraseña',
  temporary_password: 'Contraseña temporal',
  plan_id: 'Plan',
  price_monthly: 'Precio mensual',
  code: 'Código',
  channel: 'Canal',
  subject: 'Asunto',
  body: 'Cuerpo del mensaje',
  title: 'Título',
  description: 'Descripción',
  salary_min: 'Salario mínimo',
  salary_max: 'Salario máximo',
  positions_count: 'Núm. de posiciones',
  vacancy_id: 'Vacante',
  currency: 'Moneda',
};

function friendlyFieldName(loc: unknown): string | null {
  if (!Array.isArray(loc)) return null;
  const field = loc.filter((part) => typeof part === 'string' && part !== 'body').pop();
  if (typeof field !== 'string') return null;
  return FIELD_LABELS[field] ?? field;
}

// Traduce los patrones más comunes de mensajes de validación de Pydantic al español;
// si no reconoce el patrón, deja el mensaje original (mejor que no mostrar nada).
function translateValidationMessage(msg: string): string {
  if (/not a valid email address/.test(msg)) return 'no es un correo válido';
  if (/^field required$/.test(msg) || /missing$/i.test(msg)) return 'es obligatorio';
  if (/string should have at least (\d+) character/i.test(msg)) {
    const [, n] = msg.match(/at least (\d+) character/i) ?? [];
    return `debe tener al menos ${n} caracteres`;
  }
  if (/string should have at most (\d+) character/i.test(msg)) {
    const [, n] = msg.match(/at most (\d+) character/i) ?? [];
    return `debe tener máximo ${n} caracteres`;
  }
  if (/should be a valid/i.test(msg)) return 'formato inválido';
  if (/string should match pattern/i.test(msg)) return 'formato inválido';
  if (/greater than or equal to (-?\d+(\.\d+)?)/i.test(msg)) {
    const [, n] = msg.match(/greater than or equal to (-?\d+(\.\d+)?)/i) ?? [];
    return `debe ser mayor o igual a ${n}`;
  }
  if (/less than or equal to (-?\d+(\.\d+)?)/i.test(msg)) {
    const [, n] = msg.match(/less than or equal to (-?\d+(\.\d+)?)/i) ?? [];
    return `debe ser menor o igual a ${n}`;
  }
  return msg;
}

interface ValidationDetail {
  loc?: unknown;
  msg?: unknown;
}

/** Extrae un mensaje legible del cuerpo de error `{error: {code, message, details}}` que arma el backend. */
export function apiErrorMessage(error: unknown, fallback = 'Ocurrió un error inesperado'): string {
  if (!axios.isAxiosError(error)) return fallback;

  const body = error.response?.data as { error?: { code?: string; message?: string; details?: unknown } } | undefined;
  const details = body?.error?.details;

  if (body?.error?.code === 'validation_error' && Array.isArray(details) && details.length > 0) {
    const messages = (details as ValidationDetail[])
      .filter((entry) => entry && typeof entry.msg === 'string')
      .map((entry) => {
        const field = friendlyFieldName(entry.loc);
        const msg = translateValidationMessage(entry.msg as string);
        return field ? `${field}: ${msg}` : msg;
      });
    if (messages.length > 0) return messages.join(' · ');
  }

  if (typeof body?.error?.message === 'string' && body.error.message.trim()) {
    return body.error.message;
  }

  if (error.response?.status === 403) return 'No tienes permisos para esta acción';
  if (error.response?.status === 401) return 'Tu sesión expiró, vuelve a iniciar sesión';

  return fallback;
}
