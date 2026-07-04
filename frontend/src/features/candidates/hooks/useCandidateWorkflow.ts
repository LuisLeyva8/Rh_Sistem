import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { AdvanceRequest, InstanceDetailRead } from '../../../api/types';

const KEY = (candidateId: string) => ['candidates', 'workflow', candidateId] as const;

export function useCandidateWorkflow(candidateId: string) {
  return useQuery({
    queryKey: KEY(candidateId),
    queryFn: async () => {
      const { data } = await api.get<InstanceDetailRead>(`/api/v1/candidates/${candidateId}/workflow`);
      return data;
    },
    enabled: Boolean(candidateId),
    retry: false,
  });
}

export function useAdvanceCandidateWorkflow(candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: AdvanceRequest) => {
      const { data } = await api.post<InstanceDetailRead>(
        `/api/v1/candidates/${candidateId}/workflow/advance`,
        payload,
      );
      return data;
    },
    onSuccess: (data) => {
      queryClient.setQueryData(KEY(candidateId), data);
      void queryClient.invalidateQueries({ queryKey: ['candidates', 'detail', candidateId] });
      void queryClient.invalidateQueries({ queryKey: ['candidates', 'history', candidateId] });
    },
  });
}

export function useSkipCandidateWorkflowStep(candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: AdvanceRequest) => {
      const { data } = await api.post<InstanceDetailRead>(
        `/api/v1/candidates/${candidateId}/workflow/skip`,
        payload,
      );
      return data;
    },
    onSuccess: (data) => {
      queryClient.setQueryData(KEY(candidateId), data);
      void queryClient.invalidateQueries({ queryKey: ['candidates', 'detail', candidateId] });
      void queryClient.invalidateQueries({ queryKey: ['candidates', 'history', candidateId] });
    },
  });
}
