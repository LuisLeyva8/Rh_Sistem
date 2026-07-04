import { useMutation, useQuery } from '@tanstack/react-query';
import { portalApi } from '../../../api/portalClient';
import type { PsychometricView, SubmitAnswersRequest, SubmitAnswersResponse } from '../../../api/types';

export function usePsychometricView() {
  return useQuery({
    queryKey: ['portal', 'psychometric'],
    queryFn: async () => {
      const { data } = await portalApi.get<PsychometricView>('/api/v1/candidate-portal/psychometric');
      return data;
    },
  });
}

export function useSubmitPsychometricAnswers() {
  return useMutation({
    mutationFn: async (payload: SubmitAnswersRequest) => {
      const { data } = await portalApi.post<SubmitAnswersResponse>(
        '/api/v1/candidate-portal/psychometric/answers',
        payload,
      );
      return data;
    },
  });
}
