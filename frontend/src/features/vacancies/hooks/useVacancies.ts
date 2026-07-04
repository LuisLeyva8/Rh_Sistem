import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type {
  Page,
  UserRead,
  VacancyCreate,
  VacancyRead,
  VacancyStatus,
  VacancyUpdate,
} from '../../../api/types';

const KEYS = {
  list: (params: VacancyListParams) => ['vacancies', 'list', params] as const,
  detail: (id: string) => ['vacancies', 'detail', id] as const,
};

export interface VacancyListParams {
  page: number;
  size: number;
  status?: VacancyStatus;
}

export function useVacancies(params: VacancyListParams) {
  return useQuery({
    queryKey: KEYS.list(params),
    queryFn: async () => {
      const { data } = await api.get<Page<VacancyRead>>('/api/v1/vacancies', {
        params: { page: params.page, size: params.size, status: params.status },
      });
      return data;
    },
    placeholderData: (previous) => previous, // evita parpadeo al cambiar de página
  });
}

export function useVacancy(vacancyId: string) {
  return useQuery({
    queryKey: KEYS.detail(vacancyId),
    queryFn: async () => {
      const { data } = await api.get<VacancyRead>(`/api/v1/vacancies/${vacancyId}`);
      return data;
    },
  });
}

export function useCreateVacancy() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: VacancyCreate) => {
      const { data } = await api.post<VacancyRead>('/api/v1/vacancies', payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['vacancies'] }),
  });
}

export function useUpdateVacancy(vacancyId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: VacancyUpdate) => {
      const { data } = await api.patch<VacancyRead>(`/api/v1/vacancies/${vacancyId}`, payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['vacancies'] }),
  });
}

/** Usuarios con rol RH del tenant, para el select de reclutador asignado. */
export function useRecruiters() {
  return useQuery({
    queryKey: ['users', 'recruiters'],
    queryFn: async () => {
      const { data } = await api.get<Page<UserRead>>('/api/v1/users', {
        params: { page: 1, size: 100 },
      });
      return data.items.filter((user) => user.role === 'rh' && user.status === 'active');
    },
    staleTime: 5 * 60 * 1000,
  });
}
