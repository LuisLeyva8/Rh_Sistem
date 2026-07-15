import { Sparkles } from 'lucide-react';
import { apiErrorMessage } from '../../../../api/client';
import type { CandidateRead } from '../../../../api/types';
import type { BadgeTone } from '../../../../shared/components/Badge';
import { Badge } from '../../../../shared/components/Badge';
import { Button } from '../../../../shared/components/Button';
import { EmptyState } from '../../../../shared/components/EmptyState';
import { Skeleton } from '../../../../shared/components/Skeleton';
import { useToast } from '../../../../shared/components/Toast';
import { formatDateTime } from '../../../../shared/utils/labels';
import { useCandidateNotes } from '../../hooks/useCandidates';
import { useTriggerAiAnalysis } from '../../hooks/useCandidateDocuments';

type MatchLevel = 'cumple' | 'parcial' | 'no_cumple';

interface CriterionAssessment {
  criterion: string;
  match_level: MatchLevel;
  detail: string;
}

interface TechComparison {
  matched_technologies?: string[];
  missing_technologies?: string[];
  extra_technologies?: string[];
}

interface AiProfile {
  profile_summary?: string;
  experience_years?: number | null;
  roles?: string[];
  education?: string[];
  technologies?: string[];
  achievements?: string[];
}

interface AiSummaryShape {
  profile?: AiProfile;
  criteria_breakdown?: CriterionAssessment[];
  comparison?: TechComparison;
  notes_considered?: number;
}

const MATCH_LEVEL_LABELS: Record<MatchLevel, string> = {
  cumple: 'Cumple',
  parcial: 'Parcial',
  no_cumple: 'No cumple',
};

const MATCH_LEVEL_TONES: Record<MatchLevel, BadgeTone> = {
  cumple: 'green',
  parcial: 'amber',
  no_cumple: 'red',
};

function TechList({ label, tone, items }: { label: string; tone: BadgeTone; items: string[] }) {
  if (items.length === 0) return null;
  return (
    <div>
      <p className="text-xs font-medium text-slate-500">{label}</p>
      <div className="mt-1 flex flex-wrap gap-1.5">
        {items.map((item) => (
          <Badge key={item} tone={tone}>
            {item}
          </Badge>
        ))}
      </div>
    </div>
  );
}

function NotesConsidered({ candidateId }: { candidateId: string }) {
  const { data: notes, isLoading } = useCandidateNotes(candidateId);

  if (isLoading) return <Skeleton className="h-16 w-full" />;
  if (!notes || notes.length === 0) {
    return <p className="text-sm text-slate-500">No hay notas internas registradas para este candidato.</p>;
  }

  return (
    <ul className="space-y-2">
      {notes.map((note) => (
        <li key={note.id} className="rounded-md border border-slate-200 bg-slate-50 p-3 text-sm">
          <p className="whitespace-pre-wrap text-slate-700">{note.body}</p>
          <p className="mt-1 text-xs text-slate-400">{formatDateTime(note.created_at)}</p>
        </li>
      ))}
    </ul>
  );
}

export function AiTab({ candidate }: { candidate: CandidateRead }) {
  const trigger = useTriggerAiAnalysis(candidate.id);
  const { toast } = useToast();

  const summary = (candidate.ai_summary ?? null) as AiSummaryShape | null;
  const profile = summary?.profile;
  const criteria = summary?.criteria_breakdown ?? [];
  const comparison = summary?.comparison;
  const hasBreakdown = criteria.length > 0 || comparison != null;

  return (
    <div className="space-y-6">
      <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-700">Análisis de IA</h3>
          <Button
            variant="secondary"
            loading={trigger.isPending}
            onClick={() =>
              trigger.mutate(undefined, {
                onSuccess: (data) => toast('info', data.detail),
                onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo iniciar el análisis')),
              })
            }
          >
            <Sparkles className="h-4 w-4" aria-hidden />
            Analizar CV
          </Button>
        </div>

        {candidate.ai_match_score != null ? (
          <div className="space-y-5">
            <div className="flex items-center gap-4">
              <div className="flex h-24 w-24 shrink-0 items-center justify-center rounded-full border-4 border-indigo-500 text-2xl font-bold text-indigo-600">
                {candidate.ai_match_score}%
              </div>
              <div className="text-sm text-slate-600">
                <p>Compatibilidad estimada entre el CV del candidato y los requisitos de la vacante.</p>
                {candidate.ai_match_explanation && (
                  <p className="mt-2 whitespace-pre-wrap text-slate-700">{candidate.ai_match_explanation}</p>
                )}
              </div>
            </div>

            {profile?.profile_summary && (
              <div className="rounded-md border border-slate-100 bg-slate-50 p-3 text-sm text-slate-600">
                <p className="mb-1 text-xs font-semibold text-slate-500">Resumen del perfil</p>
                <p className="whitespace-pre-wrap">{profile.profile_summary}</p>
                {profile.experience_years != null && (
                  <p className="mt-1 text-xs text-slate-400">Experiencia estimada: {profile.experience_years} años</p>
                )}
              </div>
            )}

            {!hasBreakdown && (
              <p className="text-xs text-slate-400">
                Este análisis se generó con una versión anterior sin desglose por criterio. Vuelve a ejecutar
                "Analizar CV" para obtener el detalle completo.
              </p>
            )}

            {criteria.length > 0 && (
              <div>
                <h4 className="mb-2 text-xs font-semibold text-slate-500">Comparativa CV vs. vacante por criterio</h4>
                <ul className="space-y-2">
                  {criteria.map((item) => (
                    <li key={item.criterion} className="rounded-[var(--rc-radius)] border border-slate-200 p-3">
                      <div className="mb-1 flex items-center justify-between gap-2">
                        <span className="text-sm font-medium text-slate-700">{item.criterion}</span>
                        <Badge tone={MATCH_LEVEL_TONES[item.match_level]}>
                          {MATCH_LEVEL_LABELS[item.match_level]}
                        </Badge>
                      </div>
                      <p className="text-sm text-slate-600">{item.detail}</p>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {comparison && (
              <div>
                <h4 className="mb-2 text-xs font-semibold text-slate-500">Tecnologías: CV vs. vacante</h4>
                <div className="grid gap-3 sm:grid-cols-3">
                  <TechList label="Coinciden" tone="green" items={comparison.matched_technologies ?? []} />
                  <TechList label="Faltan (pide la vacante)" tone="red" items={comparison.missing_technologies ?? []} />
                  <TechList label="Extra (aporta el candidato)" tone="slate" items={comparison.extra_technologies ?? []} />
                </div>
              </div>
            )}

            <div>
              <h4 className="mb-2 text-xs font-semibold text-slate-500">Notas internas consideradas en el análisis</h4>
              <NotesConsidered candidateId={candidate.id} />
            </div>
          </div>
        ) : (
          <EmptyState
            title="Sin análisis de IA aún"
            description="Ejecuta el análisis para obtener un puntaje de compatibilidad basado en el CV del candidato."
          />
        )}
      </section>
    </div>
  );
}
