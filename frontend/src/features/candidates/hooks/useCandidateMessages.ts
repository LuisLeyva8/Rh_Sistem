import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { MessageRead, SendMessageRequest } from '../../../api/types';

const KEY = (candidateId: string) => ['candidates', 'messages', candidateId] as const;

export function useCandidateMessages(candidateId: string) {
  return useQuery({
    queryKey: KEY(candidateId),
    queryFn: async () => {
      const { data } = await api.get<MessageRead[]>(`/api/v1/candidates/${candidateId}/messages`);
      return data;
    },
    enabled: Boolean(candidateId),
  });
}

export function useSendCandidateMessage(candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: SendMessageRequest) => {
      const { data } = await api.post<MessageRead>(`/api/v1/candidates/${candidateId}/messages`, payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: KEY(candidateId) }),
  });
}
