import type { RouteObject } from 'react-router-dom';
import { RequireRole } from '../../auth/RequireRole';
import { RuleEditorPage } from './pages/RuleEditorPage';
import { RuleListPage } from './pages/RuleListPage';

const ROLES = ['tenant_admin'];

export const ruleRoutes: RouteObject[] = [
  {
    path: 'rules',
    children: [
      { index: true, element: <RequireRole roles={ROLES}><RuleListPage /></RequireRole> },
      { path: ':ruleId', element: <RequireRole roles={ROLES}><RuleEditorPage /></RequireRole> },
    ],
  },
];
