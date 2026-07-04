import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { RankingRead, RankingWeights, SnapshotRead } from '../../../api/types';

export function useRankingWeights() {
  return useQuery({
    queryKey: ['ranking-weights'],
    queryFn: async () => {
      const { data } = await api.get<RankingWeights>('/api/v1/analytics/ranking-weights');
      return data;
    },
  });
}

export function useUpdateRankingWeights() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: RankingWeights) => {
      const { data } = await api.put<RankingWeights>('/api/v1/analytics/ranking-weights', payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['ranking-weights'] }),
  });
}

export function useVacancyRanking(vacancyId: string) {
  return useQuery({
    queryKey: ['vacancies', vacancyId, 'ranking'],
    queryFn: async () => {
      const { data } = await api.get<RankingRead>(`/api/v1/vacancies/${vacancyId}/ranking`);
      return data;
    },
    enabled: Boolean(vacancyId),
  });
}

export function useLatestRankingSnapshot(vacancyId: string) {
  return useQuery({
    queryKey: ['vacancies', vacancyId, 'ranking-snapshot'],
    queryFn: async () => {
      const { data } = await api.get<SnapshotRead>(`/api/v1/vacancies/${vacancyId}/ranking/snapshot`);
      return data;
    },
    enabled: Boolean(vacancyId),
    retry: false,
  });
}

export function useCreateRankingSnapshot(vacancyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.post<SnapshotRead>(`/api/v1/vacancies/${vacancyId}/ranking/snapshot`);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['vacancies', vacancyId, 'ranking-snapshot'] }),
  });
}
