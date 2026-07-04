import type { RouteObject } from 'react-router-dom';
import { RequireRole } from '../../auth/RequireRole';
import { CandidateDetailPage } from './pages/CandidateDetailPage';
import { CandidateListPage } from './pages/CandidateListPage';

const ROLES = ['tenant_admin', 'rh'];

export const candidateRoutes: RouteObject[] = [
  {
    path: 'candidates',
    children: [
      { index: true, element: <RequireRole roles={ROLES}><CandidateListPage /></RequireRole> },
      { path: ':candidateId', element: <RequireRole roles={ROLES}><CandidateDetailPage /></RequireRole> },
    ],
  },
];
