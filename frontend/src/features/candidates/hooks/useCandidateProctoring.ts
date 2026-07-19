import { useQuery } from '@tanstack/react-query';
import { api } from '../../../api/client';
import type { EvidenceUrlRead, SessionDetailRead, SessionRead, VideoEntryRead, VideoUrlsRead } from '../../../api/types';

export function useCandidateProctoringSessions(candidateId: string) {
  return useQuery({
    queryKey: ['candidates', 'proctoring', candidateId],
    queryFn: async () => {
      const { data } = await api.get<SessionRead[]>(`/api/v1/candidates/${candidateId}/proctoring`);
      return data;
    },
    enabled: Boolean(candidateId),
  });
}

export function useProctoringSessionDetail(sessionId: string | null) {
  return useQuery({
    queryKey: ['proctoring', 'session', sessionId],
    queryFn: async () => {
      const { data } = await api.get<SessionDetailRead>(`/api/v1/proctoring/sessions/${sessionId}`);
      return data;
    },
    enabled: Boolean(sessionId),
  });
}

export async function getEvidenceUrl(eventId: string): Promise<string> {
  const { data } = await api.get<EvidenceUrlRead>(`/api/v1/proctoring/events/${eventId}/evidence`);
  return data.url;
}

/** Se activa solo cuando el video ya está `ready`: se piden URLs firmadas
 * (15 min) apenas se abre la sesión, para que el video salga junto a los
 * eventos sin que el staff tenga que pedirlo aparte. */
export function useProctoringSessionVideos(sessionId: string | null, enabled: boolean) {
  return useQuery({
    queryKey: ['proctoring', 'session', sessionId, 'videos'],
    queryFn: async () => {
      const { data } = await api.get<VideoUrlsRead>(`/api/v1/proctoring/sessions/${sessionId}/videos`);
      return data.videos;
    },
    enabled: Boolean(sessionId) && enabled,
  });
}

export type { VideoEntryRead };
