import type { RouteObject } from 'react-router-dom';
import { RequireRole } from '../../auth/RequireRole';
import { PublicProfilePage } from './pages/PublicProfilePage';

export const publicProfileRoutes: RouteObject[] = [
  {
    path: 'settings/public-profile',
    element: (
      <RequireRole roles={['tenant_admin']}>
        <PublicProfilePage />
      </RequireRole>
    ),
  },
];
