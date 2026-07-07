import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { ManualGradeRequest, PendingReviewResultRead } from '../../../api/types';

const LIST_KEY = ['technical-exams', 'pending-review'] as const;

export function usePendingExamReviews() {
  return useQuery({
    queryKey: LIST_KEY,
    queryFn: async () => {
      const { data } = await api.get<PendingReviewResultRead[]>('/api/v1/technical-exams/results/pending-review');
      return data;
    },
  });
}

export function useSubmitManualGrade() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ resultId, payload }: { resultId: string; payload: ManualGradeRequest }) => {
      const { data } = await api.post(`/api/v1/technical-exams/results/${resultId}/manual-grade`, payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: LIST_KEY }),
  });
}
