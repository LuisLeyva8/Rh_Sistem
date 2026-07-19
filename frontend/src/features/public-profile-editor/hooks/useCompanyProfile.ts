import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import { useCurrentUser } from '../../../auth/AuthContext';
import type { ProfileBlock, ProfileMode } from '../../public-site/types';

export interface CompanyProfileRead {
  slug: string;
  company_name: string;
  logo_url: string | null;
  is_published: boolean;
  accepts_public_applications: boolean;
  mode: ProfileMode;
  html_content: string | null;
  blocks: ProfileBlock[];
}

export interface CompanyProfileUpdate {
  slug?: string;
  is_published?: boolean;
  accepts_public_applications?: boolean;
  mode?: ProfileMode;
  html_content?: string | null;
  blocks?: ProfileBlock[];
}

const PROFILE_KEY = ['tenant', 'public-profile'] as const;

export function useCompanyProfile() {
  const { tenantId } = useCurrentUser();
  return useQuery({
    queryKey: PROFILE_KEY,
    queryFn: async () => {
      const { data } = await api.get<CompanyProfileRead>('/api/v1/tenant/public-profile');
      return data;
    },
    enabled: Boolean(tenantId),
  });
}

export function useUpdateCompanyProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: CompanyProfileUpdate) => {
      const { data } = await api.patch<CompanyProfileRead>(
        '/api/v1/tenant/public-profile',
        payload,
      );
      return data;
    },
    onSuccess: (data) => queryClient.setQueryData(PROFILE_KEY, data),
  });
}

/** Sube una imagen (PNG/JPEG, máx 5 MB) para un bloque `image`; la URL
 * pública resultante se guarda como `content` del bloque. */
export function useUploadProfileImage() {
  return useMutation({
    mutationFn: async (file: File) => {
      const form = new FormData();
      form.append('file', file);
      const { data } = await api.post<{ url: string }>(
        '/api/v1/tenant/public-profile/images',
        form,
      );
      return data.url;
    },
  });
}
