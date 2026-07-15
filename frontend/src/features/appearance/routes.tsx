import type { RouteObject } from 'react-router-dom';
import { RequireRole } from '../../auth/RequireRole';
import { AppearancePage } from './pages/AppearancePage';

export const appearanceRoutes: RouteObject[] = [
  {
    path: 'settings/appearance',
    element: (
      <RequireRole roles={['tenant_admin']}>
        <AppearancePage />
      </RequireRole>
    ),
  },
];
