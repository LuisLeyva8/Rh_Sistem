import { createBrowserRouter } from 'react-router-dom';
import { ExchangePage } from '../features/candidate-portal/pages/ExchangePage';
import { PortalExpiredPage } from '../features/candidate-portal/pages/PortalPlaceholderPage';
import { PsychometricTestPage } from '../features/candidate-portal/pages/PsychometricTestPage';
import { TechnicalExamPage } from '../features/candidate-portal/pages/TechnicalExamPage';

/**
 * Router separado del Portal del Candidato: sin AppShell, sin Keycloak.
 * Se monta en vez de `router` cuando la URL empieza con /portal (ver main.tsx).
 */
export const portalRouter = createBrowserRouter([
  { path: '/portal/:token', element: <ExchangePage /> },
  { path: '/portal/test', element: <PsychometricTestPage /> },
  { path: '/portal/exam', element: <TechnicalExamPage /> },
  { path: '/portal/expired', element: <PortalExpiredPage /> },
]);
