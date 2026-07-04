import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { ExamCreate, ExamDetailRead, ExamRead } from '../../../api/types';

const LIST_KEY = (vacancyId: string) => ['vacancies', vacancyId, 'technical-exams'] as const;
const DETAIL_KEY = (examId: string) => ['technical-exams', 'detail', examId] as const;

export function useVacancyTechnicalExams(vacancyId: string, options?: { poll?: boolean }) {
  return useQuery({
    queryKey: LIST_KEY(vacancyId),
    queryFn: async () => {
      const { data } = await api.get<ExamRead[]>(`/api/v1/vacancies/${vacancyId}/technical-exams`);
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
