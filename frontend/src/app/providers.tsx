import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactNode } from 'react';
import { AuthProvider } from '../auth/AuthContext';
import { ToastProvider } from '../shared/components/Toast';
import { ApplyTenantTheme } from '../shared/theme/ApplyTenantTheme';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export function Providers({ children }: { children: ReactNode }) {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ApplyTenantTheme>
          <ToastProvider>{children}</ToastProvider>
        </ApplyTenantTheme>
      </AuthProvider>
    </QueryClientProvider>
  );
}
