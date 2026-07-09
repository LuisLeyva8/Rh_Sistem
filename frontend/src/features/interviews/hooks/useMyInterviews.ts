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

/** Propia evaluación de la entrevista (o null si aún no se envía); precarga
 * el modal en modo edición. Endpoint nuevo, no está en el OpenAPI estático
 * usado por `gen:api` — tipado a mano hasta la próxima regen. */
export function useMyEvaluation(interviewId: string) {
  return useQuery({
    queryKey: ['interviews', interviewId, 'evaluations', 'mine'],
    queryFn: async () => {
      const { data } = await api.get<EvaluationRead | null>(
        `/api/v1/interviews/${interviewId}/evaluation/mine`,
      );
      return data;
    },
    enabled: Boolean(interviewId),
  });
}

export function useSubmitEvaluation(interviewId: string, candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: EvaluationCreate) => {
      const { data } = await api.post<EvaluationRead>(`/api/v1/interviews/${interviewId}/evaluation`, payload);
      return data;
    },
    onSuccess: () => {
      // La evaluación queda como nota interna del candidato y marca la
      // entrevista como completed: refrescar ambas listas además de las evaluaciones.
      void queryClient.invalidateQueries({ queryKey: ['interviews', interviewId, 'evaluations'] });
      void queryClient.invalidateQueries({ queryKey: ['candidates', 'notes', candidateId] });
      void queryClient.invalidateQueries({ queryKey: ['candidates', 'interview-evaluations', candidateId] });
      void queryClient.invalidateQueries({ queryKey: LIST_KEY });
    },
  });
}

export function useUpdateEvaluation(interviewId: string, candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: EvaluationCreate) => {
      const { data } = await api.patch<EvaluationRead>(`/api/v1/interviews/${interviewId}/evaluation`, payload);
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['interviews', interviewId, 'evaluations'] });
      void queryClient.invalidateQueries({ queryKey: ['candidates', 'interview-evaluations', candidateId] });
    },
  });
}
