import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { Page } from '../../../api/types';

export type JobApplicationStatus = 'pending' | 'approved' | 'rejected';

export interface JobApplicationRead {
  id: string;
  vacancy_id: string;
  full_name: string;
  email: string;
  phone: string | null;
  cv_file_name: string;
  status: JobApplicationStatus;
  rejection_reason: string | null;
  candidate_id: string | null;
  created_at: string;
}

const KEYS = {
  list: (vacancyId: string) => ['job-applications', vacancyId] as const,
  tenantList: (params: JobApplicationListParams) =>
    ['job-applications', 'tenant-list', params] as const,
};

export function useJobApplications(vacancyId: string) {
  return useQuery({
    queryKey: KEYS.list(vacancyId),
    queryFn: async () => {
      const { data } = await api.get<JobApplicationRead[]>(
        `/api/v1/vacancies/${vacancyId}/applications`,
      );
      return data;
    },
    enabled: Boolean(vacancyId),
  });
}

export interface JobApplicationListParams {
  page: number;
  size: number;
  status?: JobApplicationStatus;
  vacancyId?: string;
}

/** Postulaciones de todas las vacantes del tenant — para mostrarlas junto a
 * los candidatos (ver CandidateListPage), no solo dentro de una vacante. */
export function useJobApplicationsList(params: JobApplicationListParams) {
  return useQuery({
    queryKey: KEYS.tenantList(params),
    queryFn: async () => {
      const { data } = await api.get<Page<JobApplicationRead>>('/api/v1/job-applications', {
        params: {
          page: params.page,
          size: params.size,
          status: params.status,
          vacancy_id: params.vacancyId,
        },
      });
      return data;
    },
  });
}

export function useJobApplicationCvUrl() {
  return useMutation({
    mutationFn: async (applicationId: string) => {
      const { data } = await api.get<{ url: string }>(
        `/api/v1/job-applications/${applicationId}/download`,
      );
      return data.url;
    },
  });
}

/** Invalida cualquier lista de postulaciones (por vacante o tenant-wide) —
 * coincidencia por prefijo, cubre ambas queryKeys con un solo invalidate. */
function invalidateAllJobApplicationLists(queryClient: ReturnType<typeof useQueryClient>) {
  void queryClient.invalidateQueries({ queryKey: ['job-applications'] });
  void queryClient.invalidateQueries({ queryKey: ['candidates'] });
}

export function useApproveJobApplication() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (applicationId: string) => {
      const { data } = await api.post<{ candidate_id: string }>(
        `/api/v1/job-applications/${applicationId}/approve`,
      );
      return data;
    },
    onSuccess: () => invalidateAllJobApplicationLists(queryClient),
  });
}

export function useRejectJobApplication() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ applicationId, reason }: { applicationId: string; reason: string }) => {
      const { data } = await api.post<JobApplicationRead>(
        `/api/v1/job-applications/${applicationId}/reject`,
        { reason: reason || null },
      );
      return data;
    },
    onSuccess: () => invalidateAllJobApplicationLists(queryClient),
  });
}
