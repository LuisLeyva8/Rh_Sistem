import { Briefcase, Clock3, UserCheck, UserX, Users } from 'lucide-react';
import { useState } from 'react';
import { EmptyState } from '../../shared/components/EmptyState';
import { PageHeader } from '../../shared/components/PageHeader';
import { CardsSkeleton, Skeleton } from '../../shared/components/Skeleton';
import { useVacancies } from '../vacancies/hooks/useVacancies';
import { FunnelChart, StageTimesChart } from './components/charts';
import { StatCard } from './components/StatCard';
import { useFunnel, useOverview, useStageTimes } from './hooks/useAnalytics';

export function DashboardPage() {
  // '' = todas las vacantes. TODO backend: filtro por rango de fechas en /analytics/*.
  const [vacancyId, setVacancyId] = useState('');

  const overview = useOverview();
  const funnel = useFunnel(vacancyId || undefined);
  const stageTimes = useStageTimes(vacancyId || undefined);
  const { data: vacancies } = useVacancies({ page: 1, size: 100 });

  return (
    <div>
      <PageHeader
        title="Dashboard"
        description="Resumen del proceso de reclutamiento"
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

      {overview.isLoading && <CardsSkeleton count={5} />}
      {overview.isError && (
        <EmptyState
          title="No se pudo cargar el resumen"
          description="Verifica que el backend esté activo e intenta de nuevo."
        />
      )}
      {overview.data && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <StatCard label="Vacantes abiertas" value={overview.data.open_vacancies} icon={Briefcase} />
          <StatCard
            label="Candidatos activos"
            value={overview.data.active_candidates}
            icon={Users}
            hint={`${overview.data.total_candidates} en total`}
          />
          <StatCard label="Contratados" value={overview.data.hired} icon={UserCheck} />
          <StatCard label="Rechazados" value={overview.data.rejected} icon={UserX} />
          <StatCard
            label="Días promedio a contratar"
            value={(overview.data.avg_days_to_hire ?? 0).toFixed(1)}
            icon={Clock3}
          />
        </div>
      )}

      <div className="mt-4 grid gap-4 xl:grid-cols-2">
        {funnel.isLoading && <Skeleton className="h-96" />}
        {funnel.data && <FunnelChart funnel={funnel.data} />}
        {stageTimes.isLoading && <Skeleton className="h-96" />}
        {stageTimes.data &&
          (stageTimes.data.length > 0 ? (
            <StageTimesChart stageTimes={stageTimes.data} />
          ) : (
            <EmptyState
              title="Sin datos de etapas"
              description="Cuando los candidatos avancen en el proceso verás aquí el tiempo promedio por etapa."
            />
          ))}
      </div>
    </div>
  );
}
