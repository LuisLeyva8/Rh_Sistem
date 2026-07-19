import axios from 'axios';

/**
 * Cliente de la bolsa de trabajo pública y la landing: sin Keycloak, sin
 * sesión — el visitante nunca tiene token. No reutiliza `api` (ese sí
 * intenta refrescar un token de Keycloak en cada request, lo que rompería
 * aquí al no haber `initKeycloak()` corrido nunca).
 */
export const publicApi = axios.create({
  baseURL: import.meta.env.VITE_API_URL,
});
