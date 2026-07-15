import { Camera, Download } from 'lucide-react';
import { apiErrorMessage } from '../../../api/client';
import { Button } from '../../../shared/components/Button';
import { EmptyState } from '../../../shared/components/EmptyState';
import { Skeleton } from '../../../shared/components/Skeleton';
import { Table, type Column } from '../../../shared/components/Table';
import { useToast } from '../../../shared/components/Toast';
import type { RankingEntry } from '../../../api/types';
import { useCandidate } from '../../candidates/hooks/useCandidates';
import { useCreateRankingSnapshot, useVacancyRanking } from '../hooks/useRanking';
import { downloadCsv } from '../utils/csv';

function CandidateName({ candidateId }: { candidateId: string }) {
  const { data: candidate } = useCandidate(candidateId);
  return <span>{candidate?.full_name ?? candidateId}</span>;
}

export function VacancyRankingSection({ vacancyId }: { vacancyId: string }) {
  const { data: ranking, isLoading } = useVacancyRanking(vacancyId);
  const snapshot = useCreateRankingSnapshot(vacancyId);
  const { toast } = useToast();

  const columns: Column<RankingEntry>[] = [
    { header: '#', cell: (e) => e.position, className: 'w-10 text-center' },
    { header: 'Candidato', cell: (e) => <CandidateName candidateId={e.candidate_id} /> },
    { header: 'Puntaje total', cell: (e) => (e.total_score != null ? e.total_score.toFixed(1) : '—') },
    {
      header: 'Componentes',
      cell: (e) =>
        Object.entries(e.components)
          .map(([key, value]) => `${key}: ${value != null ? value.toFixed(0) : '—'}`)
          .join(' · '),
    },
  ];

  return (
    <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-sm font-semibold text-slate-700">Ranking de candidatos</h3>
        <div className="flex gap-2">
          {ranking && ranking.entries.length > 0 && (
            <Button
              size="sm"
              variant="secondary"
              onClick={() =>
                downloadCsv(
                  `ranking-${vacancyId}.csv`,
                  ['posicion', 'candidato_id', 'puntaje_total', ...Object.keys(ranking.entries[0]?.components ?? {})],
                  ranking.entries.map((e) => [
                    e.position,
                    e.candidate_id,
                    e.total_score ?? '',
                    ...Object.values(e.components).map((v) => v ?? ''),
                  ]),
                )
              }
            >
              <Download className="h-4 w-4" aria-hidden />
              CSV
            </Button>
          )}
          <Button
            size="sm"
            loading={snapshot.isPending}
            onClick={() =>
              snapshot.mutate(undefined, {
                onSuccess: () => toast('info', 'Snapshot del ranking generado (incluye explicación IA)'),
                onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo generar el snapshot')),
              })
            }
          >
            <Camera className="h-4 w-4" aria-hidden />
            Generar snapshot
          </Button>
        </div>
      </div>

      {isLoading && <Skeleton className="h-32 w-full" />}
      {ranking && ranking.entries.length === 0 && (
        <EmptyState title="Sin candidatos rankeados" description="Aún no hay candidatos evaluados para esta vacante." />
      )}
      {ranking && ranking.entries.length > 0 && <Table columns={columns} rows={ranking.entries} rowKey={(e) => e.candidate_id} />}
    </section>
  );
}
