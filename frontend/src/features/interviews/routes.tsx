import type { RouteObject } from 'react-router-dom';
import { RequireRole } from '../../auth/RequireRole';
import { MyInterviewsPage } from './pages/MyInterviewsPage';

export const interviewRoutes: RouteObject[] = [
  {
    path: 'my-interviews',
    element: (
      <RequireRole roles={['interviewer', 'rh']}>
        <MyInterviewsPage />
      </RequireRole>
    ),
  },
];
