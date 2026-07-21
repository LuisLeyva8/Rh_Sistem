import { QueryClientProvider, QueryClient } from '@tanstack/react-query';
import { StrictMode, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { RouterProvider } from 'react-router-dom';
import { api } from './api/client';
import { portalRouter } from './app/portalRouter';
import { publicSiteRouter } from './app/publicSiteRouter';
import { router } from './app/router';
import { Providers } from './app/providers';
import { ChangePasswordPage } from './auth/ChangePasswordPage';
import { initKeycloak } from './auth/keycloak';
import { LoginPage } from './auth/LoginPage';
import { VerifyEmailPage } from './auth/VerifyEmailPage';
import { ToastProvider } from './shared/components/Toast';
import './index.css';
// Editor de perfil público (features/public-profile-editor): estilos base
// de react-grid-layout/react-resizable (manijas de resize + cursores).
import 'react-grid-layout/css/styles.css';
import 'react-resizable/css/styles.css';

type Status = 'loading' | 'authenticated' | 'unauthenticated' | 'must-change-password' | 'error';

/** App interna: muestra login propio si no hay sesión, sin redirigir a Keycloak. */
function InternalApp() {
  const [status, setStatus] = useState<Status>('loading');

  // Tras login, se consulta /me para saber si el perfil quedó marcado con
  // must_change_password (reset de contraseña por un admin). Si /me falla
  // por un error transitorio, se deja pasar (fail-open) en vez de bloquear
  // el acceso por completo.
  async function afterLogin() {
    try {
      const { data } = await api.get<{ must_change_password: boolean }>('/api/v1/me');
      setStatus(data.must_change_password ? 'must-change-password' : 'authenticated');
    } catch {
      setStatus('authenticated');
    }
  }

  useEffect(() => {
    initKeycloak()
      .then((authenticated) => {
        if (authenticated) return afterLogin();
        setStatus('unauthenticated');
      })
      .catch((error: unknown) => {
        console.error('Error inicializando Keycloak', error);
        setStatus('error');
      });
  }, []);

  if (status === 'loading') return null;

  if (status === 'error') {
    return (
      <div style={{ padding: '2rem', fontFamily: 'sans-serif' }}>
        <h1>Error de autenticación</h1>
        <p>No se pudo conectar con el servidor de identidad. Verifica que Keycloak esté activo.</p>
      </div>
    );
  }

  if (status === 'unauthenticated') {
    return <LoginPage onSuccess={() => void afterLogin()} />;
  }

  if (status === 'must-change-password') {
    return <ChangePasswordPage onSuccess={() => setStatus('authenticated')} />;
  }

  return (
    <Providers>
      <RouterProvider router={router} />
    </Providers>
  );
}

const rootElement = document.getElementById('root');
if (!rootElement) throw new Error('No se encontró el elemento #root');

const root = createRoot(rootElement);
const { pathname } = window.location;
const isPortal = pathname.startsWith('/portal');
const isVerifyEmail = pathname.startsWith('/verify-email');
// Landing pública + bolsa de trabajo + perfil de empresa: sin Keycloak, sin
// cuenta. Solo la raíz exacta '/' (no cualquier prefijo) para no atropellar
// las rutas internas de `router` (dashboard, vacancies, etc. cuelgan de '/'
// dentro de InternalApp — ver app/router.tsx).
const isPublicSite = pathname === '/' || pathname.startsWith('/empleos') || pathname.startsWith('/empresas');

// Enlace de verificación de correo: pantalla pública, sin Keycloak (la
// cuenta sigue deshabilitada hasta canjear el token).
if (isVerifyEmail) {
  root.render(
    <StrictMode>
      <VerifyEmailPage />
    </StrictMode>,
  );
} else if (isPortal) {
  // El Portal del Candidato usa un JWT de corta duración (exchange), no Keycloak.
  const portalQueryClient = new QueryClient();
  root.render(
    <StrictMode>
      <QueryClientProvider client={portalQueryClient}>
        <ToastProvider>
          <RouterProvider router={portalRouter} />
        </ToastProvider>
      </QueryClientProvider>
    </StrictMode>,
  );
} else if (isPublicSite) {
  const publicQueryClient = new QueryClient();
  root.render(
    <StrictMode>
      <QueryClientProvider client={publicQueryClient}>
        <ToastProvider>
          <RouterProvider router={publicSiteRouter} />
        </ToastProvider>
      </QueryClientProvider>
    </StrictMode>,
  );
} else {
  root.render(
    <StrictMode>
      <InternalApp />
    </StrictMode>,
  );
}
