import type { RouteObject } from 'react-router-dom';
import { RequireRole } from '../../auth/RequireRole';
import { VacancyDetailPage } from './pages/VacancyDetailPage';
import { VacancyCreatePage, VacancyEditPage } from './pages/VacancyFormPage';
import { VacancyListPage } from './pages/VacancyListPage';

const ROLES = ['tenant_admin', 'rh'];

export const vacancyRoutes: RouteObject[] = [
  {
    path: 'vacancies',
    children: [
      { index: true, element: <RequireRole roles={ROLES}><VacancyListPage /></RequireRole> },
      { path: 'new', element: <RequireRole roles={ROLES}><VacancyCreatePage /></RequireRole> },
      { path: ':vacancyId', element: <RequireRole roles={ROLES}><VacancyDetailPage /></RequireRole> },
      { path: ':vacancyId/edit', element: <RequireRole roles={ROLES}><VacancyEditPage /></RequireRole> },
    ],
  },
];
