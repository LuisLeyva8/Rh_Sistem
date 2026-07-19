import { createBrowserRouter } from 'react-router-dom';
import { CompanyProfilePage } from '../features/public-site/pages/CompanyProfilePage';
import { JobBoardPage } from '../features/public-site/pages/JobBoardPage';
import { JobDetailPage } from '../features/public-site/pages/JobDetailPage';
import { LandingPage } from '../features/public-site/pages/LandingPage';

/**
 * Router del sitio público (landing + bolsa de trabajo + perfil de empresa):
 * sin AppShell, sin Keycloak, con su propio QueryClientProvider. Se monta
 * en vez de `router`/`portalRouter` cuando la URL es '/', '/empleos*' o
 * '/empresas*' (ver main.tsx).
 */
export const publicSiteRouter = createBrowserRouter([
  { path: '/', element: <LandingPage /> },
  { path: '/empleos', element: <JobBoardPage /> },
  { path: '/empleos/:vacancyId', element: <JobDetailPage /> },
  { path: '/empresas/:slug', element: <CompanyProfilePage /> },
]);
