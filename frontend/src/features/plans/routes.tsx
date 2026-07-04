import type { RouteObject } from 'react-router-dom';
import { RequireRole } from '../../auth/RequireRole';
import { PlanListPage } from './pages/PlanListPage';

export const planRoutes: RouteObject[] = [
  {
    path: 'admin/plans',
    element: (
      <RequireRole roles={['super_admin']}>
        <PlanListPage />
      </RequireRole>
    ),
  },
];
