import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { Page, PlanCreate, PlanRead, PlanUpdate } from '../../../api/types';

const LIST_KEY = ['plans', 'list'] as const;

export function usePlans(page = 1, size = 50) {
  return useQuery({
    queryKey: [...LIST_KEY, page, size],
    queryFn: async () => {
      const { data } = await api.get<Page<PlanRead>>('/api/v1/admin/plans', { params: { page, size } });
      return data;
    },
    placeholderData: (previous) => previous,
  });
}

export function useCreatePlan() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: PlanCreate) => {
      const { data } = await api.post<PlanRead>('/api/v1/admin/plans', payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: LIST_KEY }),
  });
}

export function useUpdatePlan(planId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: PlanUpdate) => {
      const { data } = await api.patch<PlanRead>(`/api/v1/admin/plans/${planId}`, payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: LIST_KEY }),
  });
}
