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

/** Extrae un mensaje legible del `detail` de FastAPI (string o lista de errores). */
export function apiErrorMessage(error: unknown, fallback = 'Ocurrió un error inesperado'): string {
  if (axios.isAxiosError(error)) {
    const detail: unknown = error.response?.data?.detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail)) {
      const first: unknown = detail[0];
      if (first && typeof first === 'object' && 'msg' in first) {
        return String((first as { msg: unknown }).msg);
      }
    }
    if (error.response?.status === 403) return 'No tienes permisos para esta acción';
  }
  return fallback;
}
