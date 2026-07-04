import type { RouteObject } from 'react-router-dom';
import { RequireRole } from '../../auth/RequireRole';
import { TestEditorPage } from './pages/TestEditorPage';
import { TestListPage } from './pages/TestListPage';

export const psychometricRoutes: RouteObject[] = [
  {
    path: 'psychometrics',
    children: [
      {
        index: true,
        element: (
          <RequireRole roles={['tenant_admin']}>
            <TestListPage
              scope="tenant"
              basePath="/psychometrics"
              title="Biblioteca Psicométrica"
              description="Pruebas psicométricas propias del tenant"
            />
          </RequireRole>
        ),
      },
      {
        path: ':testId',
        element: (
          <RequireRole roles={['tenant_admin']}>
            <TestEditorPage scope="tenant" basePath="/psychometrics" />
          </RequireRole>
        ),
      },
    ],
  },
];

export const adminPsychometricRoutes: RouteObject[] = [
  {
    path: 'admin/psychometrics',
    children: [
      {
        index: true,
        element: (
          <RequireRole roles={['super_admin']}>
            <TestListPage
              scope="global"
              basePath="/admin/psychometrics"
              title="Biblioteca Psicométrica Global"
              description="Pruebas psicométricas disponibles para todos los tenants"
            />
          </RequireRole>
        ),
      },
      {
        path: ':testId',
        element: (
          <RequireRole roles={['super_admin']}>
            <TestEditorPage scope="global" basePath="/admin/psychometrics" />
          </RequireRole>
        ),
      },
    ],
  },
];
