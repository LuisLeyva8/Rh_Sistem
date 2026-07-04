import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { Page, TenantAdminCreate, TenantCreate, TenantRead, TenantUpdate, UserRead } from '../../../api/types';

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

export function useCreateTenantAdmin(tenantId: string) {
  return useMutation({
    mutationFn: async (payload: TenantAdminCreate) => {
      const { data } = await api.post<UserRead>(`/api/v1/admin/tenants/${tenantId}/admins`, payload);
      return data;
    },
  });
}
