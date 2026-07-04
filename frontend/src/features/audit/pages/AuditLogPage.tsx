import { useState } from 'react';
import type { AuditLogRead } from '../../../api/types';
import { Badge } from '../../../shared/components/Badge';
import { EmptyState } from '../../../shared/components/EmptyState';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Pagination } from '../../../shared/components/Pagination';
import { TableSkeleton } from '../../../shared/components/Skeleton';
import { Table, type Column } from '../../../shared/components/Table';
import { formatDateTime } from '../../../shared/utils/labels';
import { useAuditLog } from '../hooks/useAuditLog';

const PAGE_SIZE = 30;

const ACTOR_LABELS: Record<AuditLogRead['actor_type'], string> = {
  user: 'Usuario',
  candidate: 'Candidato',
  anonymous: 'Anónimo',
};

export function AuditLogPage() {
  const [page, setPage] = useState(1);
  const { data, isLoading, isError } = useAuditLog(page, PAGE_SIZE);

  const columns: Column<AuditLogRead>[] = [
    { header: 'Fecha', cell: (log) => formatDateTime(log.created_at) },
    {
      header: 'Actor',
      cell: (log) => (
        <div>
          <p>{log.actor_email ?? ACTOR_LABELS[log.actor_type]}</p>
          <p className="text-xs text-slate-500">{ACTOR_LABELS[log.actor_type]}</p>
        </div>
      ),
    },
    { header: 'Método', cell: (log) => log.method },
    { header: 'Ruta', cell: (log) => <span className="font-mono text-xs">{log.path}</span> },
    {
      header: 'Estado',
      cell: (log) => (
        <Badge tone={log.status_code < 300 ? 'green' : log.status_code < 500 ? 'amber' : 'red'}>{log.status_code}</Badge>
      ),
    },
    { header: 'IP', cell: (log) => log.ip ?? '—' },
  ];

  return (
    <div>
      <PageHeader title="Auditoría" description="Bitácora de acciones sobre la API" />

      {isLoading && <TableSkeleton cols={6} />}
      {isError && <EmptyState title="No se pudo cargar la bitácora" description="Intenta de nuevo en unos momentos." />}
      {data && data.items.length === 0 && <EmptyState title="Sin registros" description="Aún no hay actividad registrada." />}
      {data && data.items.length > 0 && (
        <>
          <Table columns={columns} rows={data.items} rowKey={(log) => log.id} />
          <Pagination page={page} size={PAGE_SIZE} total={data.total} onPageChange={setPage} />
        </>
      )}
    </div>
  );
}
