import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { InterviewCreate, InterviewRead } from '../../../api/types';

const KEY = (candidateId: string) => ['candidates', 'interviews', candidateId] as const;

export function useCandidateInterviews(candidateId: string) {
  return useQuery({
    queryKey: KEY(candidateId),
    queryFn: async () => {
      const { data } = await api.get<InterviewRead[]>(`/api/v1/candidates/${candidateId}/interviews`);
      return data;
    },
    enabled: Boolean(candidateId),
  });
}

export function useScheduleInterview(candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: InterviewCreate) => {
      const { data } = await api.post<InterviewRead>(`/api/v1/candidates/${candidateId}/interviews`, payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: KEY(candidateId) }),
  });
}
