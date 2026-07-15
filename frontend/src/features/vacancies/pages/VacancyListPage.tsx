import { Plus, Search } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import type { VacancyRead, VacancyStatus, WorkMode } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { EmptyState } from '../../../shared/components/EmptyState';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Pagination } from '../../../shared/components/Pagination';
import { TableSkeleton } from '../../../shared/components/Skeleton';
import { Table, type Column } from '../../../shared/components/Table';
import { formatDate, formatMoney } from '../../../shared/utils/labels';
import { VacancyStatusBadge } from '../components/VacancyStatusBadge';
import { useVacancies } from '../hooks/useVacancies';
import {
  SENIORITY_LABELS,
  VACANCY_STATUS_LABELS,
  WORK_MODE_LABELS,
  toOptions,
} from '../types';

const PAGE_SIZE = 20;

const FILTER_SELECT_CLASSES =
  'rounded-[var(--rc-radius)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow-sm)] px-3 py-2 text-sm text-slate-700 focus:border-[var(--rc-accent)] focus:outline-none';

export function VacancyListPage() {
  const navigate = useNavigate();
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState<VacancyStatus | ''>('');
  // El backend solo filtra por status; modalidad y búsqueda se aplican sobre la página actual.
  const [workMode, setWorkMode] = useState<WorkMode | ''>('');
  const [search, setSearch] = useState('');

  const { data, isLoading, isError } = useVacancies({
    page,
    size: PAGE_SIZE,
    status: status || undefined,
  });

  const rows = useMemo(() => {
    let items = data?.items ?? [];
    if (workMode) items = items.filter((v) => v.work_mode === workMode);
    if (search.trim()) {
      const term = search.trim().toLowerCase();
      items = items.filter(
        (v) =>
          v.title.toLowerCase().includes(term) ||
          (v.department ?? '').toLowerCase().includes(term) ||
          (v.area ?? '').toLowerCase().includes(term),
      );
    }
    return items;
  }, [data, workMode, search]);

  const columns: Column<VacancyRead>[] = [
    {
      header: 'Vacante',
      cell: (v) => (
        <div>
          <p className="font-medium text-slate-800">{v.title}</p>
          <p className="text-xs text-slate-500">{v.department ?? v.area ?? '—'}</p>
        </div>
      ),
    },
    { header: 'Modalidad', cell: (v) => WORK_MODE_LABELS[v.work_mode] },
    { header: 'Nivel', cell: (v) => SENIORITY_LABELS[v.seniority] },
    {
      header: 'Salario',
      cell: (v) =>
        v.salary_min == null && v.salary_max == null
          ? '—'
          : `${formatMoney(v.salary_min, v.currency)} – ${formatMoney(v.salary_max, v.currency)}`,
    },
    { header: 'Posiciones', cell: (v) => v.positions_count, className: 'text-center' },
    { header: 'Cierre', cell: (v) => formatDate(v.closes_at) },
    { header: 'Estado', cell: (v) => <VacancyStatusBadge status={v.status} /> },
  ];

  return (
    <div>
      <PageHeader
        title="Vacantes"
        description="Posiciones abiertas y su estado en el proceso de reclutamiento"
        actions={
          <Button onClick={() => navigate('/vacancies/new')}>
            <Plus className="h-4 w-4" aria-hidden />
            Nueva vacante
          </Button>
        }
      />

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div className="relative">
          <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" aria-hidden />
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Buscar por título o departamento…"
            className={`${FILTER_SELECT_CLASSES} w-72 pl-9`}
          />
        </div>
        <select
          value={status}
          onChange={(event) => {
            setStatus(event.target.value as VacancyStatus | '');
            setPage(1);
          }}
          className={FILTER_SELECT_CLASSES}
          aria-label="Filtrar por estado"
        >
          <option value="">Todos los estados</option>
          {toOptions(VACANCY_STATUS_LABELS).map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <select
          value={workMode}
          onChange={(event) => setWorkMode(event.target.value as WorkMode | '')}
          className={FILTER_SELECT_CLASSES}
          aria-label="Filtrar por modalidad"
        >
          <option value="">Todas las modalidades</option>
          {toOptions(WORK_MODE_LABELS).map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </div>

      {isLoading && <TableSkeleton cols={7} />}
      {isError && (
        <EmptyState
          title="No se pudieron cargar las vacantes"
          description="Verifica tu conexión o intenta de nuevo en unos momentos."
        />
      )}
      {data && rows.length === 0 && (
        <EmptyState
          title="Sin vacantes"
          description={
            search || workMode || status
              ? 'Ninguna vacante coincide con los filtros aplicados.'
              : 'Crea tu primera vacante para iniciar un proceso de reclutamiento.'
          }
          action={
            !search && !workMode && !status ? (
              <Button onClick={() => navigate('/vacancies/new')}>
                <Plus className="h-4 w-4" aria-hidden />
                Nueva vacante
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
            rowKey={(v) => v.id}
            onRowClick={(v) => navigate(`/vacancies/${v.id}`)}
          />
          <Pagination page={page} size={PAGE_SIZE} total={data.total} onPageChange={setPage} />
        </>
      )}
    </div>
  );
}
