import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type {
  BlockDefinition,
  BlockRead,
  Page,
  TemplateDetailRead,
  WorkflowTemplateCreate,
  WorkflowTemplateRead,
  WorkflowTemplateStatus,
  WorkflowTemplateUpdate,
} from '../../../api/types';

const KEYS = {
  list: (params: TemplateListParams) => ['workflow-templates', 'list', params] as const,
  detail: (id: string) => ['workflow-templates', 'detail', id] as const,
};

export interface TemplateListParams {
  page: number;
  size: number;
  status?: WorkflowTemplateStatus;
}

export function useWorkflowTemplates(params: TemplateListParams) {
  return useQuery({
    queryKey: KEYS.list(params),
    queryFn: async () => {
      const { data } = await api.get<Page<WorkflowTemplateRead>>('/api/v1/workflow-templates', {
        params: { page: params.page, size: params.size, status: params.status },
      });
      return data;
    },
    placeholderData: (previous) => previous,
  });
}

export function useWorkflowTemplate(templateId: string) {
  return useQuery({
    queryKey: KEYS.detail(templateId),
    queryFn: async () => {
      const { data } = await api.get<TemplateDetailRead>(`/api/v1/workflow-templates/${templateId}`);
      return data;
    },
    enabled: Boolean(templateId),
  });
}

export function useCreateWorkflowTemplate() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: WorkflowTemplateCreate) => {
      const { data } = await api.post<WorkflowTemplateRead>('/api/v1/workflow-templates', payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['workflow-templates', 'list'] }),
  });
}

export function useUpdateWorkflowTemplate(templateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: WorkflowTemplateUpdate) => {
      const { data } = await api.patch<WorkflowTemplateRead>(`/api/v1/workflow-templates/${templateId}`, payload);
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: KEYS.detail(templateId) });
      void queryClient.invalidateQueries({ queryKey: ['workflow-templates', 'list'] });
    },
  });
}

export function useDeleteDraftTemplate() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (templateId: string) => {
      await api.delete(`/api/v1/workflow-templates/${templateId}`);
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['workflow-templates', 'list'] }),
  });
}

export function useReplaceBlocks(templateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (blocks: BlockDefinition[]) => {
      const { data } = await api.put<BlockRead[]>(`/api/v1/workflow-templates/${templateId}/blocks`, { blocks });
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: KEYS.detail(templateId) }),
  });
}

export function usePublishTemplate(templateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.post<WorkflowTemplateRead>(`/api/v1/workflow-templates/${templateId}/publish`);
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: KEYS.detail(templateId) });
      void queryClient.invalidateQueries({ queryKey: ['workflow-templates', 'list'] });
    },
  });
}

export function useArchiveTemplate(templateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.post<WorkflowTemplateRead>(`/api/v1/workflow-templates/${templateId}/archive`);
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: KEYS.detail(templateId) });
      void queryClient.invalidateQueries({ queryKey: ['workflow-templates', 'list'] });
    },
  });
}

export function useNewTemplateVersion(templateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.post<TemplateDetailRead>(`/api/v1/workflow-templates/${templateId}/new-version`);
      return data;
    },
    onSuccess: (data) => {
      queryClient.setQueryData(KEYS.detail(data.id), data);
      void queryClient.invalidateQueries({ queryKey: ['workflow-templates', 'list'] });
    },
  });
}
