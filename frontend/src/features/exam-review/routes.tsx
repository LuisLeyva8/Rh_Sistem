import type { RouteObject } from 'react-router-dom';
import { RequireRole } from '../../auth/RequireRole';
import { ExamReviewInboxPage } from './pages/ExamReviewInboxPage';

export const examReviewRoutes: RouteObject[] = [
  {
    path: 'exam-review',
    element: (
      <RequireRole roles={['tenant_admin', 'rh']}>
        <ExamReviewInboxPage />
      </RequireRole>
    ),
  },
];
