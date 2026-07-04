import Keycloak from 'keycloak-js';
import { authEvents } from './authEvents';

export const keycloak = new Keycloak({
  url: import.meta.env.VITE_KEYCLOAK_URL,
  realm: import.meta.env.VITE_KEYCLOAK_REALM,
  clientId: import.meta.env.VITE_KEYCLOAK_CLIENT_ID,
});

const REFRESH_TOKEN_KEY = 'rh_refresh_token';

function persistRefreshToken(): void {
  if (keycloak.refreshToken) localStorage.setItem(REFRESH_TOKEN_KEY, keycloak.refreshToken);
}

function clearSession(): void {
  localStorage.removeItem(REFRESH_TOKEN_KEY);
  keycloak.clearToken();
}

keycloak.onAuthRefreshSuccess = () => {
  persistRefreshToken();
  authEvents.emit('session-refreshed');
};

keycloak.onTokenExpired = () => {
  void keycloak.updateToken(30).catch(() => {
    clearSession();
    authEvents.emit('session-expired');
  });
};

/**
 * Inicializa el cliente Keycloak sin redirigir a su UI hospedada: solo
 * prepara los endpoints internos. Si hay un refresh token guardado intenta
 * restaurar la sesión; devuelve `false` si no hay sesión (el caller muestra
 * el login propio).
 */
export async function initKeycloak(): Promise<boolean> {
  // React StrictMode invoca los effects de montaje dos veces en dev;
  // keycloak.init() solo puede llamarse una vez en la vida de la instancia.
  if (!keycloak.didInitialize) {
    await keycloak.init({
      pkceMethod: 'S256',
      checkLoginIframe: false,
    });
  }

  const storedRefreshToken = localStorage.getItem(REFRESH_TOKEN_KEY);
  if (!storedRefreshToken) return false;

  keycloak.refreshToken = storedRefreshToken;
  try {
    await keycloak.updateToken(-1);
    persistRefreshToken();
    return true;
  } catch {
    clearSession();
    return false;
  }
}

/**
 * Login propio (Direct Access Grant / ROPC) contra el token endpoint de
 * Keycloak. El cliente `rh-connect-web` es público y tiene habilitado
 * `directAccessGrantsEnabled` para permitir este flujo sin redirigir.
 */
export async function loginWithPassword(username: string, password: string): Promise<void> {
  const tokenUrl = `${keycloak.authServerUrl?.replace(/\/$/, '')}/realms/${keycloak.realm}/protocol/openid-connect/token`;

  const response = await fetch(tokenUrl, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({
      grant_type: 'password',
      client_id: keycloak.clientId ?? '',
      username,
      password,
    }),
  });

  if (!response.ok) {
    throw new Error(response.status === 401 ? 'Usuario o contraseña incorrectos' : 'No se pudo iniciar sesión');
  }

  const data = (await response.json()) as { refresh_token: string };
  keycloak.refreshToken = data.refresh_token;
  await keycloak.updateToken(-1);
  persistRefreshToken();
}

export async function logout(): Promise<void> {
  const tokenUrl = `${keycloak.authServerUrl?.replace(/\/$/, '')}/realms/${keycloak.realm}/protocol/openid-connect/logout`;
  const refreshToken = keycloak.refreshToken;

  clearSession();

  if (refreshToken) {
    try {
      await fetch(tokenUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: new URLSearchParams({ client_id: keycloak.clientId ?? '', refresh_token: refreshToken }),
      });
    } catch {
      // Best-effort: si falla la revocación server-side, la sesión local ya quedó limpia.
    }
  }
}

/**
 * Devuelve un access token vigente, refrescando si expira en <30s.
 * Si el refresh falla, emite `session-expired` (la UI muestra el overlay
 * de re-login) y rechaza para que el request no salga sin token.
 */
export async function getFreshToken(): Promise<string> {
  try {
    await keycloak.updateToken(30);
  } catch (error) {
    clearSession();
    authEvents.emit('session-expired');
    throw error instanceof Error ? error : new Error('Sesión expirada');
  }
  return keycloak.token ?? '';
}
