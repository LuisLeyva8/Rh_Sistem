import { useQuery } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { FunnelRead, OverviewRead, StageTimeRead } from '../../../api/types';

// TODO backend: /analytics/* aún no acepta rango de fechas (date_from/date_to).

export function useOverview() {
  return useQuery({
    queryKey: ['analytics', 'overview'],
    queryFn: async () => {
      const { data } = await api.get<OverviewRead>('/api/v1/analytics/overview');
      return data;
    },
  });
}

export function useFunnel(vacancyId?: string) {
  return useQuery({
    queryKey: ['analytics', 'funnel', vacancyId ?? 'all'],
    queryFn: async () => {
      const { data } = await api.get<FunnelRead>('/api/v1/analytics/funnel', {
        params: vacancyId ? { vacancy_id: vacancyId } : undefined,
      });
      return data;
    },
  });
}

export function useStageTimes(vacancyId?: string) {
  return useQuery({
    queryKey: ['analytics', 'stage-times', vacancyId ?? 'all'],
    queryFn: async () => {
      const { data } = await api.get<StageTimeRead[]>('/api/v1/analytics/stage-times', {
        params: vacancyId ? { vacancy_id: vacancyId } : undefined,
      });
      return data;
    },
  });
}
