import { Plus } from 'lucide-react';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiErrorMessage } from '../../../api/client';
import type { CandidateRead, CandidateState } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { EmptyState } from '../../../shared/components/EmptyState';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Pagination } from '../../../shared/components/Pagination';
import { TableSkeleton } from '../../../shared/components/Skeleton';
import { Table, type Column } from '../../../shared/components/Table';
import { useToast } from '../../../shared/components/Toast';
import { CANDIDATE_STATE_LABELS } from '../../../shared/utils/labels';
import { formatDate } from '../../../shared/utils/labels';
import { useVacancies } from '../../vacancies/hooks/useVacancies';
import { CandidateCreateModal } from '../components/CandidateCreateModal';
import { CandidateStateBadge } from '../components/CandidateStateBadge';
import { uploadCandidateDocument } from '../hooks/useCandidateDocuments';
import { useCandidates, useCreateCandidate } from '../hooks/useCandidates';
import { toOptions } from '../types';

const PAGE_SIZE = 20;

const FILTER_SELECT_CLASSES =
  'rounded-[var(--rc-radius)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow-sm)] px-3 py-2 text-sm text-slate-700 focus:border-[var(--rc-accent)] focus:outline-none';

export function CandidateListPage() {
  const navigate = useNavigate();
  const { toast } = useToast();
  const [page, setPage] = useState(1);
  const [vacancyId, setVacancyId] = useState('');
  const [state, setState] = useState<CandidateState | ''>('');
  const [createOpen, setCreateOpen] = useState(false);

  const { data: vacancies } = useVacancies({ page: 1, size: 100 });
  const { data, isLoading, isError } = useCandidates({
    page,
    size: PAGE_SIZE,
    vacancyId: vacancyId || undefined,
    state: state || undefined,
  });
  const createCandidate = useCreateCandidate();

  const vacancyTitle = (id: string) => vacancies?.items.find((v) => v.id === id)?.title ?? '—';

  const columns: Column<CandidateRead>[] = [
    {
      header: 'Candidato',
      cell: (c) => (
        <div>
          <p className="font-medium text-slate-800">{c.full_name}</p>
          <p className="text-xs text-slate-500">{c.email}</p>
        </div>
      ),
    },
    { header: 'Vacante', cell: (c) => vacancyTitle(c.vacancy_id) },
    { header: 'Estado', cell: (c) => <CandidateStateBadge state={c.state} /> },
    { header: 'Match IA', cell: (c) => (c.ai_match_score != null ? `${c.ai_match_score}%` : '—') },
    { header: 'Registrado', cell: (c) => formatDate(c.created_at) },
  ];

  return (
    <div>
      <PageHeader
        title="Candidatos"
        description="Expedientes de candidatos en proceso de reclutamiento"
        actions={
          <Button onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4" aria-hidden />
            Nuevo candidato
          </Button>
        }
      />

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <select
          value={vacancyId}
          onChange={(event) => {
            setVacancyId(event.target.value);
            setPage(1);
          }}
          className={FILTER_SELECT_CLASSES}
          aria-label="Filtrar por vacante"
        >
          <option value="">Todas las vacantes</option>
          {(vacancies?.items ?? []).map((v) => (
            <option key={v.id} value={v.id}>
              {v.title}
            </option>
          ))}
        </select>
        <select
          value={state}
          onChange={(event) => {
            setState(event.target.value as CandidateState | '');
            setPage(1);
          }}
          className={FILTER_SELECT_CLASSES}
          aria-label="Filtrar por estado"
        >
          <option value="">Todos los estados</option>
          {toOptions(CANDIDATE_STATE_LABELS).map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </div>

      {isLoading && <TableSkeleton cols={5} />}
      {isError && (
        <EmptyState
          title="No se pudieron cargar los candidatos"
          description="Verifica tu conexión o intenta de nuevo en unos momentos."
        />
      )}
      {data && data.items.length === 0 && (
        <EmptyState
          title="Sin candidatos"
          description={
            vacancyId || state
              ? 'Ningún candidato coincide con los filtros aplicados.'
              : 'Registra tu primer candidato para iniciar el proceso.'
          }
          action={
            !vacancyId && !state ? (
              <Button onClick={() => setCreateOpen(true)}>
                <Plus className="h-4 w-4" aria-hidden />
                Nuevo candidato
              </Button>
            ) : undefined
          }
        />
      )}
      {data && data.items.length > 0 && (
        <>
          <Table
            columns={columns}
            rows={data.items}
            rowKey={(c) => c.id}
            onRowClick={(c) => navigate(`/candidates/${c.id}`)}
          />
          <Pagination page={page} size={PAGE_SIZE} total={data.total} onPageChange={setPage} />
        </>
      )}

      <CandidateCreateModal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        submitting={createCandidate.isPending}
        defaultVacancyId={vacancyId || undefined}
        onSubmit={(payload, cvFile) =>
          createCandidate.mutate(payload, {
            onSuccess: async (candidate) => {
              if (cvFile) {
                try {
                  await uploadCandidateDocument(candidate.id, cvFile, 'cv');
                } catch (error) {
                  toast('error', apiErrorMessage(error, 'Candidato creado, pero no se pudo subir el CV'));
                }
              }
              toast('success', 'Candidato registrado');
              setCreateOpen(false);
              navigate(`/candidates/${candidate.id}`);
            },
            onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo registrar al candidato')),
          })
        }
      />
    </div>
  );
}
