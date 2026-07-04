import type { RouteObject } from 'react-router-dom';
import { RequireRole } from '../../auth/RequireRole';
import { DashboardPage } from './DashboardPage';

export const dashboardRoutes: RouteObject[] = [
  {
    path: 'dashboard',
    element: (
      <RequireRole roles={['tenant_admin', 'rh']}>
        <DashboardPage />
      </RequireRole>
    ),
  },
];
