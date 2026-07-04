import type { RouteObject } from 'react-router-dom';
import { RequireRole } from '../../auth/RequireRole';
import { MessageTemplateListPage } from './pages/MessageTemplateListPage';

export const messagingRoutes: RouteObject[] = [
  {
    path: 'messaging',
    element: (
      <RequireRole roles={['tenant_admin']}>
        <MessageTemplateListPage />
      </RequireRole>
    ),
  },
];
