import axios from 'axios';
import type { TenantTextSize, TenantThemeStyle } from './types';

const PORTAL_TOKEN_KEY = 'portal_token';
const PORTAL_META_KEY = 'portal_meta';

export interface PortalSession {
  purpose: 'psychometric_test' | 'technical_exam';
  candidateName: string;
  expiresAt: number; // epoch ms
  themeStyle: TenantThemeStyle;
  textSize: TenantTextSize;
  primaryColor: string | null;
  secondaryColor: string | null;
  titleColor: string | null;
  subtitleColor: string | null;
  buttonTextColor: string | null;
  inputTextColor: string | null;
}

/**
 * Cliente del Portal del Candidato. NO usa Keycloak: el bearer proviene de
 * `POST /candidate-portal/exchange` y vive en sessionStorage (token de corta
 * duración, con propósito limitado por `TokenPurpose`).
 */
export const portalApi = axios.create({
  baseURL: import.meta.env.VITE_API_URL,
});

portalApi.interceptors.request.use((config) => {
  const token = sessionStorage.getItem(PORTAL_TOKEN_KEY);
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

export function savePortalSession(accessToken: string, session: PortalSession): void {
  sessionStorage.setItem(PORTAL_TOKEN_KEY, accessToken);
  sessionStorage.setItem(PORTAL_META_KEY, JSON.stringify(session));
}

export function getPortalSession(): PortalSession | null {
  const raw = sessionStorage.getItem(PORTAL_META_KEY);
  if (!raw || !sessionStorage.getItem(PORTAL_TOKEN_KEY)) return null;
  try {
    const session = JSON.parse(raw) as PortalSession;
    if (session.expiresAt <= Date.now()) {
      clearPortalSession();
      return null;
    }
    return session;
  } catch {
    return null;
  }
}

export function clearPortalSession(): void {
  sessionStorage.removeItem(PORTAL_TOKEN_KEY);
  sessionStorage.removeItem(PORTAL_META_KEY);
}
