import { QueryClientProvider, QueryClient } from '@tanstack/react-query';
import { StrictMode, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { RouterProvider } from 'react-router-dom';
import { portalRouter } from './app/portalRouter';
import { router } from './app/router';
import { Providers } from './app/providers';
import { initKeycloak } from './auth/keycloak';
import { LoginPage } from './auth/LoginPage';
import { ToastProvider } from './shared/components/Toast';
import './index.css';

type Status = 'loading' | 'authenticated' | 'unauthenticated' | 'error';

/** App interna: muestra login propio si no hay sesión, sin redirigir a Keycloak. */
function InternalApp() {
  const [status, setStatus] = useState<Status>('loading');

  useEffect(() => {
    initKeycloak()
      .then((authenticated) => setStatus(authenticated ? 'authenticated' : 'unauthenticated'))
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
    return <LoginPage onSuccess={() => setStatus('authenticated')} />;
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
const isPortal = window.location.pathname.startsWith('/portal');

// El Portal del Candidato usa un JWT de corta duración (exchange), no Keycloak.
if (isPortal) {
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
} else {
  root.render(
    <StrictMode>
      <InternalApp />
    </StrictMode>,
  );
}
