import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type {
  AssignExamRequest,
  AssignmentRead,
  AssignRequest,
  ExamAssignmentRead,
  ExamRead,
  ExamResultRead,
  Page,
  ResultRead,
  TestRead,
} from '../../../api/types';

const PSYCH_KEY = (candidateId: string) => ['candidates', 'psychometrics', candidateId] as const;
const EXAM_KEY = (candidateId: string) => ['candidates', 'technical-exams', candidateId] as const;

export function useCandidatePsychometrics(candidateId: string) {
  return useQuery({
    queryKey: PSYCH_KEY(candidateId),
    queryFn: async () => {
      const { data } = await api.get<ResultRead[]>(`/api/v1/candidates/${candidateId}/psychometrics`);
      return data;
    },
    enabled: Boolean(candidateId),
  });
}

export function useAssignPsychometricTest(candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: AssignRequest) => {
      const { data } = await api.post<AssignmentRead>(`/api/v1/candidates/${candidateId}/psychometrics`, payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: PSYCH_KEY(candidateId) }),
  });
}

export function useCancelPsychometricAssignment(candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (resultId: string) => {
      const { data } = await api.post<ResultRead>(
        `/api/v1/candidates/${candidateId}/psychometrics/${resultId}/cancel`,
      );
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: PSYCH_KEY(candidateId) }),
  });
}

/** Biblioteca de pruebas psicométricas del tenant, para el select de asignación. */
export function usePsychometricTests() {
  return useQuery({
    queryKey: ['psychometric-tests', 'active'],
    queryFn: async () => {
      const { data } = await api.get<Page<TestRead>>('/api/v1/psychometric-tests', {
        params: { page: 1, size: 100, is_active: true },
      });
      return data.items;
    },
    staleTime: 5 * 60 * 1000,
  });
}

export function useCandidateExamResults(candidateId: string) {
  return useQuery({
    queryKey: EXAM_KEY(candidateId),
    queryFn: async () => {
      const { data } = await api.get<ExamResultRead[]>(`/api/v1/candidates/${candidateId}/technical-exams`);
      return data;
    },
    enabled: Boolean(candidateId),
  });
}

export function useAssignTechnicalExam(candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: AssignExamRequest) => {
      const { data } = await api.post<ExamAssignmentRead>(
        `/api/v1/candidates/${candidateId}/technical-exams`,
        payload,
      );
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: EXAM_KEY(candidateId) }),
  });
}

export function useCancelExamAssignment(candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (resultId: string) => {
      const { data } = await api.post<ExamResultRead>(
        `/api/v1/candidates/${candidateId}/technical-exams/${resultId}/cancel`,
      );
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: EXAM_KEY(candidateId) }),
  });
}

export function useUploadExamScan(candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ resultId, file }: { resultId: string; file: File }) => {
      const form = new FormData();
      form.append('file', file);
      // Sin header explícito: el navegador arma el boundary del multipart
      // solo — fijarlo a mano se lo pisa y el body queda sin boundary.
      const { data } = await api.post<ExamResultRead>(
        `/api/v1/candidates/${candidateId}/technical-exams/${resultId}/scan`,
        form,
      );
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: EXAM_KEY(candidateId) }),
  });
}

/** Exámenes técnicos listos de la vacante del candidato, para el select de asignación. */
export function useVacancyExams(vacancyId: string) {
  return useQuery({
    queryKey: ['vacancies', vacancyId, 'technical-exams'],
    queryFn: async () => {
      const { data } = await api.get<ExamRead[]>(`/api/v1/vacancies/${vacancyId}/technical-exams`);
      return data.filter((exam) => exam.status === 'ready');
    },
    enabled: Boolean(vacancyId),
  });
}
