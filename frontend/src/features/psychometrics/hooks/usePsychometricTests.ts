import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { Page, TestCreate, TestDetailRead, TestRead, TestUpdate } from '../../../api/types';

export type TestScope = 'tenant' | 'global';

function basePath(scope: TestScope): string {
  return scope === 'global' ? '/api/v1/admin/psychometric-tests' : '/api/v1/psychometric-tests';
}

const KEYS = {
  list: (scope: TestScope, page: number) => ['psychometric-tests', scope, 'list', page] as const,
  detail: (scope: TestScope, id: string) => ['psychometric-tests', scope, 'detail', id] as const,
};

export function usePsychometricTestList(scope: TestScope, page: number, size = 20) {
  return useQuery({
    queryKey: KEYS.list(scope, page),
    queryFn: async () => {
      const { data } = await api.get<Page<TestRead>>(basePath(scope), { params: { page, size } });
      return data;
    },
    placeholderData: (previous) => previous,
  });
}

export function usePsychometricTest(scope: TestScope, testId: string) {
  return useQuery({
    queryKey: KEYS.detail(scope, testId),
    queryFn: async () => {
      const { data } = await api.get<TestDetailRead>(`${basePath(scope)}/${testId}`);
      return data;
    },
    enabled: Boolean(testId),
  });
}

export function useCreatePsychometricTest(scope: TestScope) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: TestCreate) => {
      const { data } = await api.post<TestDetailRead>(basePath(scope), payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['psychometric-tests', scope, 'list'] }),
  });
}

export function useUpdatePsychometricTest(scope: TestScope, testId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: TestUpdate) => {
      const { data } = await api.patch<TestDetailRead>(`${basePath(scope)}/${testId}`, payload);
      return data;
    },
    onSuccess: (data) => {
      queryClient.setQueryData(KEYS.detail(scope, testId), data);
      void queryClient.invalidateQueries({ queryKey: ['psychometric-tests', scope, 'list'] });
    },
  });
}
