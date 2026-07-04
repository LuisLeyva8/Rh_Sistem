import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { EvaluationCreate, EvaluationRead, InterviewRead } from '../../../api/types';

const LIST_KEY = ['interviews', 'mine'] as const;

export function useMyInterviews() {
  return useQuery({
    queryKey: LIST_KEY,
    queryFn: async () => {
      const { data } = await api.get<InterviewRead[]>('/api/v1/interviews/mine');
      return data;
    },
  });
}

export function useCancelInterview() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (interviewId: string) => {
      const { data } = await api.post<InterviewRead>(`/api/v1/interviews/${interviewId}/cancel`);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: LIST_KEY }),
  });
}

export function useMarkInterviewNoShow() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (interviewId: string) => {
      const { data } = await api.post<InterviewRead>(`/api/v1/interviews/${interviewId}/no-show`);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: LIST_KEY }),
  });
}

export function useInterviewEvaluations(interviewId: string) {
  return useQuery({
    queryKey: ['interviews', interviewId, 'evaluations'],
    queryFn: async () => {
      const { data } = await api.get<EvaluationRead[]>(`/api/v1/interviews/${interviewId}/evaluations`);
      return data;
    },
    enabled: Boolean(interviewId),
  });
}

export function useSubmitEvaluation(interviewId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: EvaluationCreate) => {
      const { data } = await api.post<EvaluationRead>(`/api/v1/interviews/${interviewId}/evaluation`, payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['interviews', interviewId, 'evaluations'] }),
  });
}
