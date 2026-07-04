import type { RouteObject } from 'react-router-dom';
import { RequireRole } from '../../auth/RequireRole';
import { WorkflowEditorPage } from './pages/WorkflowEditorPage';
import { WorkflowListPage } from './pages/WorkflowListPage';

const ROLES = ['tenant_admin'];

export const workflowRoutes: RouteObject[] = [
  {
    path: 'workflows',
    children: [
      { index: true, element: <RequireRole roles={ROLES}><WorkflowListPage /></RequireRole> },
      { path: ':templateId', element: <RequireRole roles={ROLES}><WorkflowEditorPage /></RequireRole> },
    ],
  },
];
