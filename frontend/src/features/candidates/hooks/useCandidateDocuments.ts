import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { AnalysisQueuedResponse, DocumentRead, DocumentType, DownloadUrlRead } from '../../../api/types';

const DOCS_KEY = (candidateId: string) => ['candidates', 'documents', candidateId] as const;

export function useCandidateDocuments(candidateId: string) {
  return useQuery({
    queryKey: DOCS_KEY(candidateId),
    queryFn: async () => {
      const { data } = await api.get<DocumentRead[]>(`/api/v1/candidates/${candidateId}/documents`);
      return data;
    },
    enabled: Boolean(candidateId),
  });
}

export function useUploadCandidateDocument(candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ file, docType }: { file: File; docType: DocumentType }) => {
      const form = new FormData();
      form.append('file', file);
      form.append('doc_type', docType);
      // Sin header explícito: el navegador arma el boundary del multipart
      // solo — fijarlo a mano se lo pisa y el body queda sin boundary.
      const { data } = await api.post<DocumentRead>(`/api/v1/candidates/${candidateId}/documents`, form);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: DOCS_KEY(candidateId) }),
  });
}

export function useDeleteDocument(candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (documentId: string) => {
      await api.delete(`/api/v1/documents/${documentId}`);
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: DOCS_KEY(candidateId) }),
  });
}

export async function getDocumentDownloadUrl(documentId: string): Promise<string> {
  const { data } = await api.get<DownloadUrlRead>(`/api/v1/documents/${documentId}/download`);
  return data.url;
}

/** Sube un documento fuera del contexto de `useUploadCandidateDocument` (candidateId aún no conocido, p. ej. en el alta). */
export async function uploadCandidateDocument(
  candidateId: string,
  file: File,
  docType: DocumentType,
): Promise<DocumentRead> {
  const form = new FormData();
  form.append('file', file);
  form.append('doc_type', docType);
  // Sin header explícito: el navegador arma el boundary del multipart
  // solo — fijarlo a mano se lo pisa y el body queda sin boundary.
  const { data } = await api.post<DocumentRead>(`/api/v1/candidates/${candidateId}/documents`, form);
  return data;
}

export function useTriggerAiAnalysis(candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.post<AnalysisQueuedResponse>(`/api/v1/candidates/${candidateId}/ai-analysis`);
      return data;
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['candidates', 'detail', candidateId] }),
  });
}
