import { Plus } from 'lucide-react';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiErrorMessage } from '../../../api/client';
import type { RuleRead } from '../../../api/types';
import { Badge } from '../../../shared/components/Badge';
import { Button } from '../../../shared/components/Button';
import { EmptyState } from '../../../shared/components/EmptyState';
import { ConfirmDialog } from '../../../shared/components/Modal';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Pagination } from '../../../shared/components/Pagination';
import { TableSkeleton } from '../../../shared/components/Skeleton';
import { Table, type Column } from '../../../shared/components/Table';
import { useToast } from '../../../shared/components/Toast';
import { RULE_EVENT_TYPE_LABELS } from '../types';
import { useDeleteRule, useRules } from '../hooks/useRules';

const PAGE_SIZE = 20;

export function RuleListPage() {
  const navigate = useNavigate();
  const { toast } = useToast();
  const [page, setPage] = useState(1);
  const [deleteTarget, setDeleteTarget] = useState<RuleRead | null>(null);
  const { data, isLoading, isError } = useRules({ page, size: PAGE_SIZE });
  const deleteRule = useDeleteRule();

  const columns: Column<RuleRead>[] = [
    {
      header: 'Regla',
      cell: (r) => (
        <div>
          <p className="font-medium text-slate-800">{r.name}</p>
          {r.description && <p className="text-xs text-slate-500">{r.description}</p>}
        </div>
      ),
    },
    { header: 'Evento', cell: (r) => RULE_EVENT_TYPE_LABELS[r.event_type] },
    { header: 'Estado', cell: (r) => <Badge tone={r.is_active ? 'green' : 'slate'}>{r.is_active ? 'Activa' : 'Inactiva'}</Badge> },
    {
      header: '',
      cell: (r) => (
        <Button
          size="sm"
          variant="ghost"
          onClick={(event) => {
            event.stopPropagation();
            setDeleteTarget(r);
          }}
        >
          Eliminar
        </Button>
      ),
      className: 'text-right',
    },
  ];

  return (
    <div>
      <PageHeader
        title="Motor de Reglas"
        description="Automatizaciones disparadas por cambios de estado del candidato"
        actions={
          <Button onClick={() => navigate('/rules/new')}>
            <Plus className="h-4 w-4" aria-hidden />
            Nueva regla
          </Button>
        }
      />

      {isLoading && <TableSkeleton cols={4} />}
      {isError && <EmptyState title="No se pudieron cargar las reglas" description="Intenta de nuevo en unos momentos." />}
      {data && data.items.length === 0 && (
        <EmptyState
          title="Sin reglas"
          description="Crea tu primera automatización."
          action={
            <Button onClick={() => navigate('/rules/new')}>
              <Plus className="h-4 w-4" aria-hidden />
              Nueva regla
            </Button>
          }
        />
      )}
      {data && data.items.length > 0 && (
        <>
          <Table columns={columns} rows={data.items} rowKey={(r) => r.id} onRowClick={(r) => navigate(`/rules/${r.id}`)} />
          <Pagination page={page} size={PAGE_SIZE} total={data.total} onPageChange={setPage} />
        </>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() =>
          deleteTarget &&
          deleteRule.mutate(deleteTarget.id, {
            onSuccess: () => {
              toast('success', 'Regla eliminada');
              setDeleteTarget(null);
            },
            onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo eliminar la regla')),
          })
        }
        title="Eliminar regla"
        message={`Se eliminará la regla "${deleteTarget?.name}". Esta acción no se puede deshacer.`}
        confirmLabel="Eliminar"
        destructive
        loading={deleteRule.isPending}
      />
    </div>
  );
}
