import type { RouteObject } from 'react-router-dom';
import { RequireRole } from '../../auth/RequireRole';
import { UserListPage } from './pages/UserListPage';

export const userRoutes: RouteObject[] = [
  {
    path: 'users',
    element: (
      <RequireRole roles={['super_admin', 'tenant_admin']}>
        <UserListPage />
      </RequireRole>
    ),
  },
];
