import type { RouteObject } from 'react-router-dom';
import { RequireRole } from '../../auth/RequireRole';
import { ReportsPage } from './pages/ReportsPage';

export const reportRoutes: RouteObject[] = [
  {
    path: 'reports',
    element: (
      <RequireRole roles={['tenant_admin', 'rh']}>
        <ReportsPage />
      </RequireRole>
    ),
  },
];
