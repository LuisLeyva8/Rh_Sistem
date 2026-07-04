import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { ExecutionLogRead, Page, RuleCreate, RuleEventType, RuleRead, RuleUpdate } from '../../../api/types';

const KEYS = {
  list: (params: RuleListParams) => ['rules', 'list', params] as const,
  detail: (id: string) => ['rules', 'detail', id] as const,
};

export interface RuleListParams {
  page: number;
  size: number;
  eventType?: RuleEventType;
  isActive?: boolean;
}

export function useRules(params: RuleListParams) {
  return useQuery({
    queryKey: KEYS.list(params),
    queryFn: async () => {
      const { data } = await api.get<Page<RuleRead>>('/api/v1/rules', {
        params: { page: params.page, size: params.size, event_type: params.eventType, is_active: params.isActive },
      });
      return data;
    },
    placeholderData: (previous) => previous,
  });
}

export function useRule(ruleId: string) {
  return useQuery({
    queryKey: KEYS.detail(ruleId),
    queryFn: async () => {
      const { data } = await api.get<RuleRead>(`/api/v1/rules/${ruleId}`);
      return data;
    },
    enabled: Boolean(ruleId),
  });
}

export function useCreateRule() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: RuleCreate) => {
      const { data } = await api.post<RuleRead>('/api/v1/rules', payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['rules', 'list'] }),
  });
}

export function useUpdateRule(ruleId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: RuleUpdate) => {
      const { data } = await api.patch<RuleRead>(`/api/v1/rules/${ruleId}`, payload);
      return data;
    },
    onSuccess: (data) => {
      queryClient.setQueryData(KEYS.detail(ruleId), data);
      void queryClient.invalidateQueries({ queryKey: ['rules', 'list'] });
    },
  });
}

export function useDeleteRule() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (ruleId: string) => {
      await api.delete(`/api/v1/rules/${ruleId}`);
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['rules', 'list'] }),
  });
}

export function useRuleExecutions(ruleId: string) {
  return useQuery({
    queryKey: ['rules', ruleId, 'executions'],
    queryFn: async () => {
      const { data } = await api.get<ExecutionLogRead[]>(`/api/v1/rules/${ruleId}/executions`);
      return data;
    },
    enabled: Boolean(ruleId),
  });
}
