import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { ExamCreate, ExamDetailRead, ExamRead, ManualExamCreate } from '../../../api/types';

const LIST_KEY = (vacancyId: string) => ['vacancies', vacancyId, 'technical-exams'] as const;
const DETAIL_KEY = (examId: string) => ['technical-exams', 'detail', examId] as const;

export function useVacancyTechnicalExams(
  vacancyId: string,
  options?: { poll?: boolean; includeArchived?: boolean },
) {
  return useQuery({
    queryKey: options?.includeArchived ? [...LIST_KEY(vacancyId), 'archived'] : LIST_KEY(vacancyId),
    queryFn: async () => {
      const { data } = await api.get<ExamRead[]>(`/api/v1/vacancies/${vacancyId}/technical-exams`, {
        params: options?.includeArchived ? { include_archived: true } : undefined,
      });
      return data;
    },
    enabled: Boolean(vacancyId),
    refetchInterval: (query) => {
      if (!options?.poll) return false;
      const exams = query.state.data;
      return exams?.some((e) => e.status === 'generating') ? 4000 : false;
    },
  });
}

export function useCreateTechnicalExam(vacancyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: ExamCreate) => {
      const { data } = await api.post<ExamRead>(`/api/v1/vacancies/${vacancyId}/technical-exams`, payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: LIST_KEY(vacancyId) }),
  });
}

export function useCreateManualTechnicalExam(vacancyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: ManualExamCreate) => {
      const { data } = await api.post<ExamDetailRead>(
        `/api/v1/vacancies/${vacancyId}/technical-exams/manual`,
        payload,
      );
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: LIST_KEY(vacancyId) }),
  });
}

export function useUpdateManualTechnicalExam(vacancyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ examId, payload }: { examId: string; payload: ManualExamCreate }) => {
      const { data } = await api.patch<ExamDetailRead>(`/api/v1/technical-exams/${examId}`, payload);
      return data;
    },
    onSuccess: (_data, variables) => {
      void queryClient.invalidateQueries({ queryKey: LIST_KEY(vacancyId) });
      void queryClient.invalidateQueries({ queryKey: DETAIL_KEY(variables.examId) });
    },
  });
}

export function useTechnicalExamDetail(examId: string | null) {
  return useQuery({
    queryKey: DETAIL_KEY(examId ?? ''),
    queryFn: async () => {
      const { data } = await api.get<ExamDetailRead>(`/api/v1/technical-exams/${examId}`);
      return data;
    },
    enabled: Boolean(examId),
  });
}

export function useArchiveTechnicalExam(vacancyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (examId: string) => {
      const { data } = await api.post<ExamRead>(`/api/v1/technical-exams/${examId}/archive`);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: LIST_KEY(vacancyId) }),
  });
}

export function useUnarchiveTechnicalExam(vacancyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (examId: string) => {
      const { data } = await api.post<ExamRead>(`/api/v1/technical-exams/${examId}/unarchive`);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: LIST_KEY(vacancyId) }),
  });
}
