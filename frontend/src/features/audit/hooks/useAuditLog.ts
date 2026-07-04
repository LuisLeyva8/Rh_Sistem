import { useQuery } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { AuditLogRead, Page } from '../../../api/types';

export function useAuditLog(page: number, size = 30) {
  return useQuery({
    queryKey: ['audit-log', page],
    queryFn: async () => {
      const { data } = await api.get<Page<AuditLogRead>>('/api/v1/audit-log', { params: { page, size } });
      return data;
    },
    placeholderData: (previous) => previous,
  });
}
