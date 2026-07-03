import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { RouterProvider } from 'react-router-dom';
import { router } from './app/router';
import { Providers } from './app/providers';
import { initKeycloak } from './auth/keycloak';
import './index.css';

const rootElement = document.getElementById('root');
if (!rootElement) throw new Error('No se encontró el elemento #root');

const root = createRoot(rootElement);

// La app solo se monta con sesión válida (login-required redirige antes).
initKeycloak()
  .then(() => {
    root.render(
      <StrictMode>
        <Providers>
          <RouterProvider router={router} />
        </Providers>
      </StrictMode>,
    );
  })
  .catch((error: unknown) => {
    console.error('Error inicializando Keycloak', error);
    root.render(
      <div style={{ padding: '2rem', fontFamily: 'sans-serif' }}>
        <h1>Error de autenticación</h1>
        <p>No se pudo conectar con el servidor de identidad. Verifica que Keycloak esté activo.</p>
      </div>,
    );
  });
