import { Plus } from 'lucide-react';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiErrorMessage } from '../../../api/client';
import type { CandidateRead, CandidateState } from '../../../api/types';
import { Badge } from '../../../shared/components/Badge';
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
import { useJobApplicationsList, type JobApplicationRead } from '../../vacancies/hooks/useJobApplications';
import { CandidateCreateModal } from '../components/CandidateCreateModal';
import { CandidateStateBadge } from '../components/CandidateStateBadge';
import { PendingApplicationModal } from '../components/PendingApplicationModal';
import { uploadCandidateDocument } from '../hooks/useCandidateDocuments';
import { useCandidates, useCreateCandidate } from '../hooks/useCandidates';
import { toOptions } from '../types';

const PAGE_SIZE = 20;

const FILTER_SELECT_CLASSES =
  'rounded-[var(--rc-radius)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow-sm)] px-3 py-2 text-sm text-slate-700 focus:border-[var(--rc-accent)] focus:outline-none';

type Row = { kind: 'candidate'; data: CandidateRead } | { kind: 'pending'; data: JobApplicationRead };

export function CandidateListPage() {
  const navigate = useNavigate();
  const { toast } = useToast();
  const [page, setPage] = useState(1);
  const [vacancyId, setVacancyId] = useState('');
  const [state, setState] = useState<CandidateState | ''>('');
  const [createOpen, setCreateOpen] = useState(false);
  const [selectedApplication, setSelectedApplication] = useState<JobApplicationRead | null>(null);

  const { data: vacancies } = useVacancies({ page: 1, size: 100 });
  const { data, isLoading, isError } = useCandidates({
    page,
    size: PAGE_SIZE,
    vacancyId: vacancyId || undefined,
    state: state || undefined,
  });
  // Postulaciones pendientes de la bolsa de trabajo: solo tienen sentido en
  // la página 1 sin filtro de estado (no son un CandidateState real) — se
  // muestran fijas arriba de la tabla, marcadas de otro color.
  const showPending = page === 1 && !state;
  const { data: pendingData } = useJobApplicationsList({
    page: 1,
    size: 50,
    status: 'pending',
    vacancyId: vacancyId || undefined,
  });
  const createCandidate = useCreateCandidate();

  const vacancyTitle = (id: string) => vacancies?.items.find((v) => v.id === id)?.title ?? '—';

  const pendingRows: Row[] = showPending
    ? (pendingData?.items ?? []).map((a) => ({ kind: 'pending' as const, data: a }))
    : [];
  const candidateRows: Row[] = (data?.items ?? []).map((c) => ({ kind: 'candidate' as const, data: c }));
  const rows: Row[] = [...pendingRows, ...candidateRows];

  const columns: Column<Row>[] = [
    {
      header: 'Candidato',
      cell: (row) => (
        <div>
          <p className="font-medium text-slate-800">{row.data.full_name}</p>
          <p className="text-xs text-slate-500">{row.data.email}</p>
        </div>
      ),
    },
    { header: 'Vacante', cell: (row) => vacancyTitle(row.data.vacancy_id) },
    {
      header: 'Estado',
      cell: (row) =>
        row.kind === 'pending' ? (
          <Badge tone="amber">Pendiente de aprobar</Badge>
        ) : (
          <CandidateStateBadge state={row.data.state} />
        ),
    },
    {
      header: 'Match IA',
      cell: (row) =>
        row.kind === 'candidate' && row.data.ai_match_score != null
          ? `${row.data.ai_match_score}%`
          : '—',
    },
    { header: 'Registrado', cell: (row) => formatDate(row.data.created_at) },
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
      {data && rows.length === 0 && (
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
      {data && rows.length > 0 && (
        <>
          <Table
            columns={columns}
            rows={rows}
            rowKey={(row) => row.data.id}
            rowClassName={(row) => (row.kind === 'pending' ? 'bg-amber-50 hover:bg-amber-100' : '')}
            onRowClick={(row) =>
              row.kind === 'pending'
                ? setSelectedApplication(row.data)
                : navigate(`/candidates/${row.data.id}`)
            }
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

      <PendingApplicationModal
        application={selectedApplication}
        vacancyTitle={selectedApplication ? vacancyTitle(selectedApplication.vacancy_id) : ''}
        onClose={() => setSelectedApplication(null)}
        onApproved={(candidateId) => navigate(`/candidates/${candidateId}`)}
      />
    </div>
  );
}
