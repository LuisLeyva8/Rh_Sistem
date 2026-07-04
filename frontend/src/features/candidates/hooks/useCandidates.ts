import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type {
  CandidateCreate,
  CandidateRead,
  CandidateState,
  CandidateUpdate,
  NoteCreate,
  NoteRead,
  Page,
  StateHistoryRead,
  TransitionRequest,
  UserRead,
} from '../../../api/types';

const KEYS = {
  list: (params: CandidateListParams) => ['candidates', 'list', params] as const,
  detail: (id: string) => ['candidates', 'detail', id] as const,
  history: (id: string) => ['candidates', 'history', id] as const,
  notes: (id: string) => ['candidates', 'notes', id] as const,
};

export interface CandidateListParams {
  page: number;
  size: number;
  vacancyId?: string;
  state?: CandidateState;
}

export function useCandidates(params: CandidateListParams) {
  return useQuery({
    queryKey: KEYS.list(params),
    queryFn: async () => {
      const { data } = await api.get<Page<CandidateRead>>('/api/v1/candidates', {
        params: { page: params.page, size: params.size, vacancy_id: params.vacancyId, state: params.state },
      });
      return data;
    },
    placeholderData: (previous) => previous,
  });
}

export function useCandidate(candidateId: string) {
  return useQuery({
    queryKey: KEYS.detail(candidateId),
    queryFn: async () => {
      const { data } = await api.get<CandidateRead>(`/api/v1/candidates/${candidateId}`);
      return data;
    },
    enabled: Boolean(candidateId),
  });
}

export function useCreateCandidate() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: CandidateCreate) => {
      const { data } = await api.post<CandidateRead>('/api/v1/candidates', payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['candidates', 'list'] }),
  });
}

export function useUpdateCandidate(candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: CandidateUpdate) => {
      const { data } = await api.patch<CandidateRead>(`/api/v1/candidates/${candidateId}`, payload);
      return data;
    },
    onSuccess: (data) => {
      queryClient.setQueryData(KEYS.detail(candidateId), data);
      void queryClient.invalidateQueries({ queryKey: ['candidates', 'list'] });
    },
  });
}

export function useTransitionCandidate(candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: TransitionRequest) => {
      const { data } = await api.post<CandidateRead>(`/api/v1/candidates/${candidateId}/transition`, payload);
      return data;
    },
    onSuccess: (data) => {
      queryClient.setQueryData(KEYS.detail(candidateId), data);
      void queryClient.invalidateQueries({ queryKey: ['candidates', 'list'] });
      void queryClient.invalidateQueries({ queryKey: KEYS.history(candidateId) });
    },
  });
}

export function useCandidateHistory(candidateId: string) {
  return useQuery({
    queryKey: KEYS.history(candidateId),
    queryFn: async () => {
      const { data } = await api.get<StateHistoryRead[]>(`/api/v1/candidates/${candidateId}/history`);
      return data;
    },
    enabled: Boolean(candidateId),
  });
}

export function useCandidateNotes(candidateId: string) {
  return useQuery({
    queryKey: KEYS.notes(candidateId),
    queryFn: async () => {
      const { data } = await api.get<NoteRead[]>(`/api/v1/candidates/${candidateId}/notes`);
      return data;
    },
    enabled: Boolean(candidateId),
  });
}

export function useAddCandidateNote(candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: NoteCreate) => {
      const { data } = await api.post<NoteRead>(`/api/v1/candidates/${candidateId}/notes`, payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: KEYS.notes(candidateId) }),
  });
}

/** Usuarios con rol entrevistador, para el select de entrevistador asignado. */
export function useInterviewers() {
  return useQuery({
    queryKey: ['users', 'interviewers'],
    queryFn: async () => {
      const { data } = await api.get<Page<UserRead>>('/api/v1/users', { params: { page: 1, size: 100 } });
      return data.items.filter((user) => user.role === 'interviewer' && user.status === 'active');
    },
    staleTime: 5 * 60 * 1000,
  });
}
