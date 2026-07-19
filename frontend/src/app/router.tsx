import { createBrowserRouter } from 'react-router-dom';
import { RequireRole } from '../auth/RequireRole';
import { ComingSoonPage } from '../shared/components/ComingSoonPage';
import { AppShell } from '../shared/layouts/AppShell';
import { appearanceRoutes } from '../features/appearance/routes';
import { auditRoutes } from '../features/audit/routes';
import { candidateRoutes } from '../features/candidates/routes';
import { dashboardRoutes } from '../features/dashboard/routes';
import { examReviewRoutes } from '../features/exam-review/routes';
import { ForbiddenPage } from '../features/home/ForbiddenPage';
import { HomePage } from '../features/home/HomePage';
import { interviewRoutes } from '../features/interviews/routes';
import { messagingRoutes } from '../features/messaging/routes';
import { adminPsychometricRoutes, psychometricRoutes } from '../features/psychometrics/routes';
import { planRoutes } from '../features/plans/routes';
import { publicProfileRoutes } from '../features/public-profile-editor/routes';
import { reportRoutes } from '../features/reports/routes';
import { ruleRoutes } from '../features/rules/routes';
import { tenantRoutes } from '../features/tenants/routes';
import { userRoutes } from '../features/users/routes';
import { vacancyRoutes } from '../features/vacancies/routes';
import { workflowRoutes } from '../features/workflows/routes';

/** Rutas cuyo módulo aún no está construido: guard real, UI placeholder. */
const PLACEHOLDER_ROUTES: { path: string; title: string; roles: string[] }[] = [
  { path: 'admin/ai-usage', title: 'Uso de IA', roles: ['super_admin'] },
];

// Ambos root paths montan el mismo AppShell/children: la landing pública
// se quedó con '/' (ver main.tsx), así que el acceso de staff vive en
// '/login' — se deja '/' también aquí por si algún deep-link viejo llega a
// montar este router (defensivo, no debería ocurrir en uso normal).
const APP_CHILDREN = [
  { index: true, element: <HomePage /> },
  ...dashboardRoutes,
  ...vacancyRoutes,
  ...candidateRoutes,
  ...examReviewRoutes,
  ...workflowRoutes,
  ...psychometricRoutes,
  ...adminPsychometricRoutes,
  ...interviewRoutes,
  ...messagingRoutes,
  ...ruleRoutes,
  ...reportRoutes,
  ...auditRoutes,
  ...userRoutes,
  ...tenantRoutes,
  ...planRoutes,
  ...appearanceRoutes,
  ...publicProfileRoutes,
  ...PLACEHOLDER_ROUTES.map(({ path, title, roles }) => ({
    path,
    element: (
      <RequireRole roles={roles}>
        <ComingSoonPage title={title} />
      </RequireRole>
    ),
  })),
];

export const router = createBrowserRouter([
  { path: '/', element: <AppShell />, children: APP_CHILDREN },
  { path: '/login', element: <AppShell />, children: APP_CHILDREN },
  {
    path: '/forbidden',
    element: <ForbiddenPage />,
  },
]);
