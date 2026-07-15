import { Plus } from 'lucide-react';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiErrorMessage } from '../../../api/client';
import type { WorkflowTemplateRead, WorkflowTemplateStatus } from '../../../api/types';
import { Badge } from '../../../shared/components/Badge';
import { Button } from '../../../shared/components/Button';
import { EmptyState } from '../../../shared/components/EmptyState';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Pagination } from '../../../shared/components/Pagination';
import { TableSkeleton } from '../../../shared/components/Skeleton';
import { Table, type Column } from '../../../shared/components/Table';
import { useToast } from '../../../shared/components/Toast';
import { WORKFLOW_TEMPLATE_STATUS_LABELS, formatDate } from '../../../shared/utils/labels';
import { TemplateCreateModal } from '../components/TemplateCreateModal';
import { useCreateWorkflowTemplate, useWorkflowTemplates } from '../hooks/useWorkflowTemplates';
import { WORKFLOW_TEMPLATE_STATUS_TONES, toOptions } from '../types';

const PAGE_SIZE = 20;

const FILTER_SELECT_CLASSES =
  'rounded-[var(--rc-radius)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow-sm)] px-3 py-2 text-sm text-slate-700 focus:border-[var(--rc-accent)] focus:outline-none';

export function WorkflowListPage() {
  const navigate = useNavigate();
  const { toast } = useToast();
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState<WorkflowTemplateStatus | ''>('');
  const [createOpen, setCreateOpen] = useState(false);

  const { data, isLoading, isError } = useWorkflowTemplates({ page, size: PAGE_SIZE, status: status || undefined });
  const createTemplate = useCreateWorkflowTemplate();

  const columns: Column<WorkflowTemplateRead>[] = [
    {
      header: 'Plantilla',
      cell: (t) => (
        <div>
          <p className="font-medium text-slate-800">{t.name}</p>
          {t.description && <p className="text-xs text-slate-500">{t.description}</p>}
        </div>
      ),
    },
    { header: 'Versión', cell: (t) => `v${t.version}`, className: 'text-center' },
    { header: 'Estado', cell: (t) => <Badge tone={WORKFLOW_TEMPLATE_STATUS_TONES[t.status]}>{WORKFLOW_TEMPLATE_STATUS_LABELS[t.status]}</Badge> },
    { header: 'Creada', cell: (t) => formatDate(t.created_at) },
  ];

  return (
    <div>
      <PageHeader
        title="Workflows"
        description="Plantillas del proceso de reclutamiento por bloques"
        actions={
          <Button onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4" aria-hidden />
            Nueva plantilla
          </Button>
        }
      />

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <select
          value={status}
          onChange={(event) => {
            setStatus(event.target.value as WorkflowTemplateStatus | '');
            setPage(1);
          }}
          className={FILTER_SELECT_CLASSES}
          aria-label="Filtrar por estado"
        >
          <option value="">Todos los estados</option>
          {toOptions(WORKFLOW_TEMPLATE_STATUS_LABELS).map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </div>

      {isLoading && <TableSkeleton cols={4} />}
      {isError && (
        <EmptyState
          title="No se pudieron cargar las plantillas"
          description="Verifica tu conexión o intenta de nuevo en unos momentos."
        />
      )}
      {data && data.items.length === 0 && (
        <EmptyState
          title="Sin plantillas"
          description={status ? 'Ninguna plantilla coincide con el filtro aplicado.' : 'Crea tu primera plantilla de workflow.'}
          action={
            !status ? (
              <Button onClick={() => setCreateOpen(true)}>
                <Plus className="h-4 w-4" aria-hidden />
                Nueva plantilla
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
            rowKey={(t) => t.id}
            onRowClick={(t) => navigate(`/workflows/${t.id}`)}
          />
          <Pagination page={page} size={PAGE_SIZE} total={data.total} onPageChange={setPage} />
        </>
      )}

      <TemplateCreateModal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        submitting={createTemplate.isPending}
        onSubmit={(payload) =>
          createTemplate.mutate(payload, {
            onSuccess: (template) => {
              toast('success', 'Plantilla creada');
              setCreateOpen(false);
              navigate(`/workflows/${template.id}`);
            },
            onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo crear la plantilla')),
          })
        }
      />
    </div>
  );
}
