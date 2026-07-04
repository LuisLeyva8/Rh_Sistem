import type { RouteObject } from 'react-router-dom';
import { RequireRole } from '../../auth/RequireRole';
import { TenantDetailPage } from './pages/TenantDetailPage';
import { TenantListPage } from './pages/TenantListPage';

const ROLES = ['super_admin'];

export const tenantRoutes: RouteObject[] = [
  {
    path: 'admin/tenants',
    children: [
      { index: true, element: <RequireRole roles={ROLES}><TenantListPage /></RequireRole> },
      { path: ':tenantId', element: <RequireRole roles={ROLES}><TenantDetailPage /></RequireRole> },
    ],
  },
];
