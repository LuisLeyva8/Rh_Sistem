import { Download } from 'lucide-react';
import { useState } from 'react';
import { EmptyState } from '../../../shared/components/EmptyState';
import { Button } from '../../../shared/components/Button';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Skeleton } from '../../../shared/components/Skeleton';
import { CANDIDATE_STATE_LABELS, CANDIDATE_STATE_ORDER } from '../../../shared/utils/labels';
import { FunnelChart, StageTimesChart } from '../../dashboard/components/charts';
import { useFunnel, useOverview, useStageTimes } from '../../dashboard/hooks/useAnalytics';
import { useVacancies } from '../../vacancies/hooks/useVacancies';
import { RankingWeightsForm } from '../components/RankingWeightsForm';
import { VacancyRankingSection } from '../components/VacancyRankingSection';
import { downloadCsv } from '../utils/csv';

export function ReportsPage() {
  const [vacancyId, setVacancyId] = useState('');
  const { data: vacancies } = useVacancies({ page: 1, size: 100 });
  const overview = useOverview();
  const funnel = useFunnel(vacancyId || undefined);
  const stageTimes = useStageTimes(vacancyId || undefined);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Reportes"
        description="Embudo, tiempos por etapa y ranking de candidatos"
        actions={
          <select
            value={vacancyId}
            onChange={(event) => setVacancyId(event.target.value)}
            className="rounded-[var(--rc-radius)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow-sm)] px-3 py-2 text-sm text-slate-700 focus:border-[var(--rc-accent)] focus:outline-none"
            aria-label="Filtrar por vacante"
          >
            <option value="">Todas las vacantes</option>
            {(vacancies?.items ?? []).map((vacancy) => (
              <option key={vacancy.id} value={vacancy.id}>
                {vacancy.title}
              </option>
            ))}
          </select>
        }
      />

      {overview.data && (
        <div className="grid gap-4 sm:grid-cols-3">
          <div className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-4">
            <p className="text-xs text-slate-500">Candidatos totales</p>
            <p className="text-2xl font-bold text-slate-800">{overview.data.total_candidates}</p>
          </div>
          <div className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-4">
            <p className="text-xs text-slate-500">Contratados</p>
            <p className="text-2xl font-bold text-slate-800">{overview.data.hired}</p>
          </div>
          <div className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-4">
            <p className="text-xs text-slate-500">Días promedio a contratar</p>
            <p className="text-2xl font-bold text-slate-800">{(overview.data.avg_days_to_hire ?? 0).toFixed(1)}</p>
          </div>
        </div>
      )}

      <div className="grid gap-4 xl:grid-cols-2">
        <div>
          {funnel.isLoading && <Skeleton className="h-96" />}
          {funnel.data && (
            <>
              <FunnelChart funnel={funnel.data} />
              <div className="mt-2 flex justify-end">
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() =>
                    downloadCsv(
                      'embudo.csv',
                      ['etapa', 'candidatos'],
                      CANDIDATE_STATE_ORDER.map((state) => [
                        CANDIDATE_STATE_LABELS[state],
                        funnel.data!.counts[state] ?? 0,
                      ]),
                    )
                  }
                >
                  <Download className="h-4 w-4" aria-hidden />
                  CSV
                </Button>
              </div>
            </>
          )}
        </div>
        <div>
          {stageTimes.isLoading && <Skeleton className="h-96" />}
          {stageTimes.data &&
            (stageTimes.data.length > 0 ? (
              <>
                <StageTimesChart stageTimes={stageTimes.data} />
                <div className="mt-2 flex justify-end">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() =>
                      downloadCsv(
                        'tiempos-por-etapa.csv',
                        ['etapa', 'dias_promedio', 'muestras'],
                        stageTimes.data!.map((item) => [item.state, item.avg_days.toFixed(1), item.samples]),
                      )
                    }
                  >
                    <Download className="h-4 w-4" aria-hidden />
                    CSV
                  </Button>
                </div>
              </>
            ) : (
              <EmptyState title="Sin datos de etapas" description="Aún no hay suficientes candidatos con historial." />
            ))}
        </div>
      </div>

      <RankingWeightsForm />

      {vacancyId ? (
        <VacancyRankingSection vacancyId={vacancyId} />
      ) : (
        <EmptyState title="Ranking por vacante" description="Selecciona una vacante arriba para ver su ranking de candidatos." />
      )}
    </div>
  );
}
