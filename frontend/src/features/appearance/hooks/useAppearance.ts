import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { TenantAppearanceRead, TenantAppearanceUpdate } from '../../../api/types';
import { useCurrentUser } from '../../../auth/AuthContext';

const APPEARANCE_KEY = ['tenant', 'appearance'] as const;

/** Color/estilo de la propia empresa. Habilitado para cualquier usuario con
 * tenant (no solo tenant_admin): el tema se aplica a todos los roles. */
export function useAppearance() {
  const { tenantId } = useCurrentUser();
  return useQuery({
    queryKey: APPEARANCE_KEY,
    queryFn: async () => {
      const { data } = await api.get<TenantAppearanceRead>('/api/v1/tenant/appearance');
      return data;
    },
    enabled: Boolean(tenantId),
    staleTime: 5 * 60 * 1000,
  });
}

export function useUpdateAppearance() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: TenantAppearanceUpdate) => {
      const { data } = await api.patch<TenantAppearanceRead>('/api/v1/tenant/appearance', payload);
      return data;
    },
    onSuccess: (data) => queryClient.setQueryData(APPEARANCE_KEY, data),
  });
}
