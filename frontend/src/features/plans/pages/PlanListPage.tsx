import { Pencil, Plus } from 'lucide-react';
import { useState } from 'react';
import { apiErrorMessage } from '../../../api/client';
import type { PlanRead } from '../../../api/types';
import { Badge } from '../../../shared/components/Badge';
import { Button } from '../../../shared/components/Button';
import { EmptyState } from '../../../shared/components/EmptyState';
import { PageHeader } from '../../../shared/components/PageHeader';
import { TableSkeleton } from '../../../shared/components/Skeleton';
import { Table, type Column } from '../../../shared/components/Table';
import { useToast } from '../../../shared/components/Toast';
import { formatMoney } from '../../../shared/utils/labels';
import { PlanFormModal } from '../components/PlanFormModal';
import { useCreatePlan, usePlans, useUpdatePlan } from '../hooks/usePlans';

function ActivateButton({ plan }: { plan: PlanRead }) {
  const update = useUpdatePlan(plan.id);
  const { toast } = useToast();
  return (
    <Button
      size="sm"
      variant="ghost"
      loading={update.isPending}
      onClick={() =>
        update.mutate(
          { is_active: !plan.is_active },
          {
            onSuccess: () => toast('success', plan.is_active ? 'Plan desactivado' : 'Plan activado'),
            onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo cambiar el estado')),
          },
        )
      }
    >
      {plan.is_active ? 'Desactivar' : 'Activar'}
    </Button>
  );
}

export function PlanListPage() {
  const { data, isLoading, isError } = usePlans();
  const createPlan = useCreatePlan();
  const { toast } = useToast();
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<PlanRead | undefined>(undefined);
  const updatePlan = useUpdatePlan(editing?.id ?? '');

  const columns: Column<PlanRead>[] = [
    {
      header: 'Plan',
      cell: (p) => (
        <div>
          <p className="font-medium text-slate-800">{p.name}</p>
          {p.description && <p className="text-xs text-slate-500">{p.description}</p>}
        </div>
      ),
    },
    { header: 'Precio mensual', cell: (p) => formatMoney(p.price_monthly) },
    { header: 'Límites', cell: (p) => <span className="font-mono text-xs">{Object.keys(p.limits).length} clave(s)</span> },
    { header: 'Estado', cell: (p) => <Badge tone={p.is_active ? 'green' : 'slate'}>{p.is_active ? 'Activo' : 'Inactivo'}</Badge> },
    {
      header: '',
      cell: (p) => (
        <div className="flex items-center justify-end gap-1">
          <ActivateButton plan={p} />
          <Button
            size="sm"
            variant="ghost"
            onClick={() => {
              setEditing(p);
              setModalOpen(true);
            }}
            aria-label="Editar plan"
          >
            <Pencil className="h-4 w-4" aria-hidden />
          </Button>
        </div>
      ),
      className: 'text-right',
    },
  ];

  return (
    <div>
      <PageHeader
        title="Planes"
        description="Planes de suscripción disponibles para las empresas"
        actions={
          <Button
            onClick={() => {
              setEditing(undefined);
              setModalOpen(true);
            }}
          >
            <Plus className="h-4 w-4" aria-hidden />
            Nuevo plan
          </Button>
        }
      />

      {isLoading && <TableSkeleton cols={5} />}
      {isError && <EmptyState title="No se pudieron cargar los planes" description="Intenta de nuevo en unos momentos." />}
      {data && data.items.length === 0 && (
        <EmptyState
          title="Sin planes"
          description="Crea el primer plan de suscripción."
          action={
            <Button onClick={() => setModalOpen(true)}>
              <Plus className="h-4 w-4" aria-hidden />
              Nuevo plan
            </Button>
          }
        />
      )}
      {data && data.items.length > 0 && <Table columns={columns} rows={data.items} rowKey={(p) => p.id} />}

      <PlanFormModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        plan={editing}
        submitting={createPlan.isPending || updatePlan.isPending}
        onSubmit={(payload) => {
          if (editing) {
            updatePlan.mutate(payload, {
              onSuccess: () => {
                toast('success', 'Plan actualizado');
                setModalOpen(false);
              },
              onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo actualizar el plan')),
            });
          } else {
            createPlan.mutate(payload, {
              onSuccess: () => {
                toast('success', 'Plan creado');
                setModalOpen(false);
              },
              onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo crear el plan')),
            });
          }
        }}
      />
    </div>
  );
}
