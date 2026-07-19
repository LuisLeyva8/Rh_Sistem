import { useMutation, useQuery } from '@tanstack/react-query';
import { publicApi } from '../../../api/publicClient';
import type { Page } from '../../../api/types';
import type {
  PublicCompanyRead,
  PublicJobFilters,
  PublicVacancyRead,
  PublicVacancySummary,
} from '../types';

const KEYS = {
  list: (params: PublicJobFilters) => ['public-jobs', 'list', params] as const,
  detail: (id: string) => ['public-jobs', 'detail', id] as const,
  company: (slug: string) => ['public-jobs', 'company', slug] as const,
};

export function usePublicJobs(params: PublicJobFilters) {
  return useQuery({
    queryKey: KEYS.list(params),
    queryFn: async () => {
      const { data } = await publicApi.get<Page<PublicVacancySummary>>('/api/v1/public/jobs', {
        params,
      });
      return data;
    },
    placeholderData: (previous) => previous,
  });
}

export function usePublicJob(vacancyId: string) {
  return useQuery({
    queryKey: KEYS.detail(vacancyId),
    queryFn: async () => {
      const { data } = await publicApi.get<PublicVacancyRead>(`/api/v1/public/jobs/${vacancyId}`);
      return data;
    },
    enabled: Boolean(vacancyId),
  });
}

export function usePublicCompany(slug: string) {
  return useQuery({
    queryKey: KEYS.company(slug),
    queryFn: async () => {
      const { data } = await publicApi.get<PublicCompanyRead>(`/api/v1/public/companies/${slug}`);
      return data;
    },
    enabled: Boolean(slug),
  });
}

export interface ApplyPayload {
  vacancyId: string;
  fullName: string;
  email: string;
  phone: string;
  file: File;
  /** Honeypot: siempre vacío para un humano; ver ApplyModal. */
  website: string;
}

export function useApplyToJob() {
  return useMutation({
    mutationFn: async (payload: ApplyPayload) => {
      const form = new FormData();
      form.append('full_name', payload.fullName);
      form.append('email', payload.email);
      if (payload.phone) form.append('phone', payload.phone);
      form.append('website', payload.website);
      form.append('file', payload.file);
      const { data } = await publicApi.post<{ message: string }>(
        `/api/v1/public/jobs/${payload.vacancyId}/apply`,
        form,
      );
      return data;
    },
  });
}
