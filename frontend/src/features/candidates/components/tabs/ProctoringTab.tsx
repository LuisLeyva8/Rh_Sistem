import { ImageDown, Loader2, PlayCircle } from 'lucide-react';
import { useRef, useState } from 'react';
import { apiErrorMessage } from '../../../../api/client';
import type { CandidateRead, EventRead, VideoEntryRead } from '../../../../api/types';
import { Badge } from '../../../../shared/components/Badge';
import { Button } from '../../../../shared/components/Button';
import { EmptyState } from '../../../../shared/components/EmptyState';
import { Skeleton } from '../../../../shared/components/Skeleton';
import { useToast } from '../../../../shared/components/Toast';
import { formatDateTime } from '../../../../shared/utils/labels';
import {
  getEvidenceUrl,
  useCandidateProctoringSessions,
  useProctoringSessionDetail,
  useProctoringSessionVideos,
} from '../../hooks/useCandidateProctoring';
import { PROCTORING_EVENT_LABELS, PROCTORING_SEVERITY_TONES } from '../../types';

/** Video (y offset en segundos dentro de él) donde ocurrió el evento —
 * el mejor match si cae dentro del rango grabado, si no el más cercano. */
function findMoment(videos: VideoEntryRead[], occurredAt: string) {
  const t = new Date(occurredAt).getTime();
  let best: { video: VideoEntryRead; offset: number } | null = null;
  let bestDistance = Infinity;
  for (const video of videos) {
    const start = new Date(video.started_at).getTime();
    const end = new Date(video.ended_at).getTime();
    const distance = t < start ? start - t : t > end ? t - end : 0;
    if (distance < bestDistance) {
      bestDistance = distance;
      best = { video, offset: Math.max(0, (t - start) / 1000) };
    }
  }
  return best;
}

/** El backend le pide una segunda opinión a un modelo de visión sobre la
 * captura de `multiple_faces` (el cliente no es confiable solo) — muestra
 * el resultado una vez que el worker lo procesa. */
function faceVerificationNote(event: EventRead): string | null {
  if (event.event_type !== 'multiple_faces') return null;
  const details = event.details as { face_verification?: { face_count?: number } } | null;
  const faceCount = details?.face_verification?.face_count;
  if (faceCount == null) {
    return event.evidence_object_key ? 'Verificando con IA…' : null;
  }
  return faceCount >= 2
    ? `IA confirmó ${faceCount} rostros`
    : `IA solo detectó ${faceCount} rostro — posible falso positivo`;
}

export function ProctoringTab({ candidate }: { candidate: CandidateRead }) {
  const { data: sessions, isLoading } = useCandidateProctoringSessions(candidate.id);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const { data: detail } = useProctoringSessionDetail(selectedId);
  const { data: videos, isLoading: videosLoading } = useProctoringSessionVideos(
    selectedId,
    detail?.video_status === 'ready',
  );
  const { toast } = useToast();
  const videoRefs = useRef<Record<string, HTMLVideoElement | null>>({});

  if (isLoading) return <Skeleton className="h-32 w-full" />;

  if (!sessions || sessions.length === 0) {
    return (
      <EmptyState
        title="Sin sesiones de proctoring"
        description="Se generan automáticamente al presentar un examen técnico con supervisión activa."
      />
    );
  }

  const viewEvidence = async (eventId: string) => {
    try {
      const url = await getEvidenceUrl(eventId);
      window.open(url, '_blank', 'noopener,noreferrer');
    } catch (error) {
      toast('error', apiErrorMessage(error, 'No se pudo obtener la evidencia'));
    }
  };

  const jumpToMoment = (occurredAt: string) => {
    if (!videos) return;
    const match = findMoment(videos, occurredAt);
    if (!match) return;
    const el = videoRefs.current[match.video.recording_id];
    if (!el) return;
    el.currentTime = match.offset;
    void el.play();
    el.scrollIntoView({ behavior: 'smooth', block: 'center' });
  };

  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-4 lg:col-span-1">
        <h3 className="mb-3 text-sm font-semibold text-slate-700">Sesiones</h3>
        <ul className="space-y-1">
          {sessions.map((session) => (
            <li key={session.id}>
              <button
                onClick={() => setSelectedId(session.id)}
                className={`w-full rounded-md px-3 py-2 text-left text-sm ${
                  selectedId === session.id ? 'bg-indigo-50 text-indigo-700' : 'hover:bg-slate-50'
                }`}
              >
                <p className="font-medium">{formatDateTime(session.started_at)}</p>
                <p className="text-xs text-slate-500">
                  {session.status === 'active' ? 'En curso' : 'Finalizada'}
                  {session.integrity_score != null ? ` · Integridad: ${session.integrity_score}` : ''}
                </p>
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5 lg:col-span-2">
        {!detail && <p className="text-sm text-slate-500">Selecciona una sesión para ver el detalle.</p>}
        {detail && (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-700">Detalle de sesión</h3>
              <span className="text-sm text-slate-600">
                Integridad en vivo: <span className="font-semibold">{detail.live_integrity_score}</span>
              </span>
            </div>

            {detail.video_status === 'ready' && (
              <div className="space-y-2 rounded-[var(--rc-radius)] border border-slate-200 p-3">
                <p className="text-sm font-medium text-slate-700">Video de la sesión (con audio)</p>
                {videosLoading && <Skeleton className="h-40 w-full" />}
                {videos?.length === 0 && (
                  <p className="text-sm text-slate-500">No hay video disponible para esta sesión.</p>
                )}
                {videos?.map((video) => (
                  <video
                    key={video.recording_id}
                    ref={(el) => {
                      videoRefs.current[video.recording_id] = el;
                    }}
                    controls
                    className="w-full rounded-md"
                    src={video.url}
                  />
                ))}
              </div>
            )}
            {detail.video_status === 'consolidating' && (
              <p className="flex items-center gap-2 text-sm text-slate-500">
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                Procesando video de la sesión…
              </p>
            )}
            {detail.video_status === 'failed' && (
              <p className="text-sm text-red-600">No se pudo procesar el video de esta sesión.</p>
            )}

            {detail.events.length === 0 && <p className="text-sm text-slate-500">Sin eventos registrados.</p>}
            {detail.events.length > 0 && (
              <ul className="space-y-2">
                {detail.events.map((event) => (
                  <li
                    key={event.id}
                    className="flex items-center justify-between rounded-[var(--rc-radius)] border border-slate-200 p-3 text-sm"
                  >
                    <div>
                      <p className="font-medium text-slate-800">{PROCTORING_EVENT_LABELS[event.event_type]}</p>
                      <p className="text-xs text-slate-500">{formatDateTime(event.occurred_at)}</p>
                      {faceVerificationNote(event) && (
                        <p className="text-xs text-slate-400">{faceVerificationNote(event)}</p>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone={PROCTORING_SEVERITY_TONES[event.severity]}>{event.severity}</Badge>
                      {videos && videos.length > 0 && (
                        <Button
                          size="sm"
                          variant="ghost"
                          title="Ver momento en el video"
                          onClick={() => jumpToMoment(event.occurred_at)}
                        >
                          <PlayCircle className="h-4 w-4" aria-hidden />
                        </Button>
                      )}
                      {event.evidence_object_key && (
                        <Button size="sm" variant="ghost" onClick={() => void viewEvidence(event.id)}>
                          <ImageDown className="h-4 w-4" aria-hidden />
                        </Button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
