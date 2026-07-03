import Keycloak from 'keycloak-js';

export const keycloak = new Keycloak({
  url: import.meta.env.VITE_KEYCLOAK_URL,
  realm: import.meta.env.VITE_KEYCLOAK_REALM,
  clientId: import.meta.env.VITE_KEYCLOAK_CLIENT_ID,
});

/**
 * Inicializa Keycloak con Authorization Code + PKCE.
 * `login-required` redirige al login de Keycloak si no hay sesión.
 */
export async function initKeycloak(): Promise<boolean> {
  const authenticated = await keycloak.init({
    onLoad: 'login-required',
    pkceMethod: 'S256',
    checkLoginIframe: false,
  });

  keycloak.onTokenExpired = () => {
    void keycloak.updateToken(30).catch(() => keycloak.login());
  };

  return authenticated;
}

/** Devuelve un access token vigente, refrescando si expira en <30s. */
export async function getFreshToken(): Promise<string> {
  try {
    await keycloak.updateToken(30);
  } catch {
    await keycloak.login();
  }
  return keycloak.token ?? '';
}
