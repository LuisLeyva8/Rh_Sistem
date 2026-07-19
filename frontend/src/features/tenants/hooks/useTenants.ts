import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type {
  Page,
  TenantAdminCreate,
  TenantCreate,
  TenantRead,
  TenantUpdate,
  UserRead,
  UserUpdate,
} from '../../../api/types';

const LIST_KEY = ['tenants', 'list'] as const;
const detailKey = (id: string) => ['tenants', 'detail', id] as const;

export function useTenants(page: number, size = 20) {
  return useQuery({
    queryKey: [...LIST_KEY, page, size],
    queryFn: async () => {
      const { data } = await api.get<Page<TenantRead>>('/api/v1/admin/tenants', { params: { page, size } });
      return data;
    },
    placeholderData: (previous) => previous,
  });
}

export function useTenant(tenantId: string) {
  return useQuery({
    queryKey: detailKey(tenantId),
    queryFn: async () => {
      const { data } = await api.get<TenantRead>(`/api/v1/admin/tenants/${tenantId}`);
      return data;
    },
    enabled: Boolean(tenantId),
  });
}

export function useCreateTenant() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: TenantCreate) => {
      const { data } = await api.post<TenantRead>('/api/v1/admin/tenants', payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: LIST_KEY }),
  });
}

export function useUpdateTenant(tenantId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: TenantUpdate) => {
      const { data } = await api.patch<TenantRead>(`/api/v1/admin/tenants/${tenantId}`, payload);
      return data;
    },
    onSuccess: (data) => {
      queryClient.setQueryData(detailKey(tenantId), data);
      void queryClient.invalidateQueries({ queryKey: LIST_KEY });
    },
  });
}

export function useTenantUsers(tenantId: string, page: number, size = 20) {
  return useQuery({
    queryKey: ['tenants', 'users', tenantId, page, size] as const,
    queryFn: async () => {
      const { data } = await api.get<Page<UserRead>>(`/api/v1/admin/tenants/${tenantId}/users`, {
        params: { page, size },
      });
      return data;
    },
    enabled: Boolean(tenantId),
    placeholderData: (previous) => previous,
  });
}

export function useCreateTenantAdmin(tenantId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: TenantAdminCreate) => {
      const { data } = await api.post<UserRead>(`/api/v1/admin/tenants/${tenantId}/admins`, payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['tenants', 'users', tenantId] }),
  });
}

export function useUpdateTenantUser(tenantId: string, userId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: UserUpdate) => {
      const { data } = await api.patch<UserRead>(`/api/v1/admin/tenants/${tenantId}/users/${userId}`, payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['tenants', 'users', tenantId] }),
  });
}

/** Variante de `useUpdateTenantUser` con el id pasado en cada llamada, no fijado al construir el hook. */
export function useSetTenantUserStatus(tenantId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ userId, payload }: { userId: string; payload: UserUpdate }) => {
      const { data } = await api.patch<UserRead>(`/api/v1/admin/tenants/${tenantId}/users/${userId}`, payload);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['tenants', 'users', tenantId] }),
  });
}

/** DELETE no borra: desactiva al usuario (`UserStatus.inactive`). */
export function useDeactivateTenantUser(tenantId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (userId: string) => {
      const { data } = await api.delete<UserRead>(`/api/v1/admin/tenants/${tenantId}/users/${userId}`);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['tenants', 'users', tenantId] }),
  });
}

/** Sube el logo fuera del contexto de `useUploadTenantLogo` (tenant recién creado, id aún no conocido al montar el hook). */
export async function uploadTenantLogo(tenantId: string, file: File): Promise<TenantRead> {
  const form = new FormData();
  form.append('file', file);
  // Sin header explícito: el navegador arma el boundary del multipart
  // solo — fijarlo a mano se lo pisa y el body queda sin boundary.
  const { data } = await api.post<TenantRead>(`/api/v1/admin/tenants/${tenantId}/logo`, form);
  return data;
}

export function useUploadTenantLogo(tenantId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => uploadTenantLogo(tenantId, file),
    onSuccess: (data) => {
      queryClient.setQueryData(detailKey(tenantId), data);
      void queryClient.invalidateQueries({ queryKey: LIST_KEY });
    },
  });
}
