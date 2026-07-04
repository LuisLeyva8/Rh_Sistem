import type { RouteObject } from 'react-router-dom';
import { RequireRole } from '../../auth/RequireRole';
import { AuditLogPage } from './pages/AuditLogPage';

export const auditRoutes: RouteObject[] = [
  {
    path: 'audit',
    element: (
      <RequireRole roles={['tenant_admin']}>
        <AuditLogPage />
      </RequireRole>
    ),
  },
];
