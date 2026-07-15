import { ImageDown } from 'lucide-react';
import { useState } from 'react';
import { apiErrorMessage } from '../../../../api/client';
import type { CandidateRead } from '../../../../api/types';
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
} from '../../hooks/useCandidateProctoring';
import { PROCTORING_EVENT_LABELS, PROCTORING_SEVERITY_TONES } from '../../types';

export function ProctoringTab({ candidate }: { candidate: CandidateRead }) {
  const { data: sessions, isLoading } = useCandidateProctoringSessions(candidate.id);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const { data: detail } = useProctoringSessionDetail(selectedId);
  const { toast } = useToast();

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
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone={PROCTORING_SEVERITY_TONES[event.severity]}>{event.severity}</Badge>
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
