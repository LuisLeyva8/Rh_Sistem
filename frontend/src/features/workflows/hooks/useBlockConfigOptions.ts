import { useQuery } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { MessageTemplateRead, Page, TestRead } from '../../../api/types';

/** Plantillas activas, para el selector de config del bloque `send_message`. */
export function useActiveMessageTemplates() {
  return useQuery({
    queryKey: ['workflows', 'block-config-options', 'message-templates'],
    queryFn: async () => {
      const { data } = await api.get<MessageTemplateRead[]>('/api/v1/message-templates');
      return data.filter((template) => template.is_active);
    },
    staleTime: 5 * 60 * 1000,
  });
}

/** Pruebas psicométricas activas del tenant, para el selector de config del bloque `psychometric_test`. */
export function useActivePsychometricTests() {
  return useQuery({
    queryKey: ['workflows', 'block-config-options', 'psychometric-tests'],
    queryFn: async () => {
      const { data } = await api.get<Page<TestRead>>('/api/v1/psychometric-tests', {
        params: { page: 1, size: 100, is_active: true },
      });
      return data.items;
    },
    staleTime: 5 * 60 * 1000,
  });
}
