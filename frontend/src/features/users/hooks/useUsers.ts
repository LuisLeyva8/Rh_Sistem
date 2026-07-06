import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { Page, PasswordReset, UserCreate, UserRead, UserUpdate } from '../../../api/types';

const LIST_KEY = ['users', 'list'] as const;

export function useUsers(page: number, size = 20) {
  return useQuery({
    queryKey: [...LIST_KEY, page, size],
    queryFn: async () => {
      const { data } = await api.get<Page<UserRead>>('/api/v1/users', { params: { page, size } });
      return data;
    },
    placeholderData: (previous) => previous,
  });
}

export function useCreateUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: UserCreate) => {
      const { data } = await api.post<UserRead>('/api/v1/users', payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: LIST_KEY }),
  });
}

export function useUpdateUser(userId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: UserUpdate) => {
      const { data } = await api.patch<UserRead>(`/api/v1/users/${userId}`, payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: LIST_KEY }),
  });
}

/** Variante de `useUpdateUser` con el id pasado en cada llamada, no fijado al construir el hook. */
export function useSetUserStatus() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ userId, payload }: { userId: string; payload: UserUpdate }) => {
      const { data } = await api.patch<UserRead>(`/api/v1/users/${userId}`, payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: LIST_KEY }),
  });
}

/** DELETE no borra: desactiva al usuario (`UserStatus.inactive`). */
export function useDeactivateUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (userId: string) => {
      const { data } = await api.delete<UserRead>(`/api/v1/users/${userId}`);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: LIST_KEY }),
  });
}

export function useResetPassword(userId: string) {
  return useMutation({
    mutationFn: async (payload: PasswordReset) => {
      await api.post(`/api/v1/users/${userId}/reset-password`, payload);
    },
  });
}
