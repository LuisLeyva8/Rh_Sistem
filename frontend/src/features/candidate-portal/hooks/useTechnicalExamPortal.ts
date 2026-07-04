import { useMutation, useQuery } from '@tanstack/react-query';
import { portalApi } from '../../../api/portalClient';
import type { SubmitExamAnswersRequest, SubmitExamAnswersResponse, TechnicalExamView } from '../../../api/types';

export function useTechnicalExamView() {
  return useQuery({
    queryKey: ['portal', 'technical-exam'],
    queryFn: async () => {
      const { data } = await portalApi.get<TechnicalExamView>('/api/v1/candidate-portal/technical-exam');
      return data;
    },
  });
}

export function useSubmitTechnicalExamAnswers() {
  return useMutation({
    mutationFn: async (payload: SubmitExamAnswersRequest) => {
      const { data } = await portalApi.post<SubmitExamAnswersResponse>(
        '/api/v1/candidate-portal/technical-exam/answers',
        payload,
      );
      return data;
    },
  });
}
