import { Sparkles } from 'lucide-react';
import { apiErrorMessage } from '../../../../api/client';
import type { CandidateRead } from '../../../../api/types';
import { Button } from '../../../../shared/components/Button';
import { EmptyState } from '../../../../shared/components/EmptyState';
import { useToast } from '../../../../shared/components/Toast';
import { useTriggerAiAnalysis } from '../../hooks/useCandidateDocuments';

export function AiTab({ candidate }: { candidate: CandidateRead }) {
  const trigger = useTriggerAiAnalysis(candidate.id);
  const { toast } = useToast();

  return (
    <section className="rounded-lg border border-slate-200 bg-white p-5">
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
        <div className="flex items-center gap-4">
          <div className="flex h-24 w-24 items-center justify-center rounded-full border-4 border-indigo-500 text-2xl font-bold text-indigo-600">
            {candidate.ai_match_score}%
          </div>
          <div className="text-sm text-slate-600">
            <p>Compatibilidad estimada entre el CV del candidato y los requisitos de la vacante.</p>
            <p className="mt-1 text-xs text-slate-400">
              Explicación textual del componente y desglose por criterio: pendiente de endpoint en backend.
            </p>
          </div>
        </div>
      ) : (
        <EmptyState
          title="Sin análisis de IA aún"
          description="Ejecuta el análisis para obtener un puntaje de compatibilidad basado en el CV del candidato."
        />
      )}
    </section>
  );
}
