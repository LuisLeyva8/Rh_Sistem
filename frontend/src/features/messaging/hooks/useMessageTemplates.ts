import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { MessageTemplateCreate, MessageTemplateRead, MessageTemplateUpdate } from '../../../api/types';

const LIST_KEY = ['message-templates', 'list'] as const;

export function useMessageTemplates() {
  return useQuery({
    queryKey: LIST_KEY,
    queryFn: async () => {
      const { data } = await api.get<MessageTemplateRead[]>('/api/v1/message-templates');
      return data;
    },
  });
}

export function useCreateMessageTemplate() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: MessageTemplateCreate) => {
      const { data } = await api.post<MessageTemplateRead>('/api/v1/message-templates', payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: LIST_KEY }),
  });
}

export function useUpdateMessageTemplate(templateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: MessageTemplateUpdate) => {
      const { data } = await api.patch<MessageTemplateRead>(`/api/v1/message-templates/${templateId}`, payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: LIST_KEY }),
  });
}
