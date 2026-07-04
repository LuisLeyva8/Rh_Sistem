import { Pencil, UserPlus } from 'lucide-react';
import { useState } from 'react';
import { useParams } from 'react-router-dom';
import { apiErrorMessage } from '../../../api/client';
import { Badge } from '../../../shared/components/Badge';
import { Button } from '../../../shared/components/Button';
import { EmptyState } from '../../../shared/components/EmptyState';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Skeleton } from '../../../shared/components/Skeleton';
import { useToast } from '../../../shared/components/Toast';
import { formatDate, TENANT_STATUS_LABELS } from '../../../shared/utils/labels';
import { usePlans } from '../../plans/hooks/usePlans';
import { TenantAdminFormModal } from '../components/TenantAdminFormModal';
import { TenantFormModal } from '../components/TenantFormModal';
import { useCreateTenantAdmin, useTenant, useUpdateTenant } from '../hooks/useTenants';

const STATUS_TONE: Record<string, 'green' | 'amber' | 'red' | 'slate'> = {
  active: 'green',
  suspended: 'amber',
  blocked_payment: 'red',
  cancelled: 'slate',
};

export function TenantDetailPage() {
  const { tenantId = '' } = useParams();
  const { data: tenant, isLoading, isError } = useTenant(tenantId);
  const { data: plans } = usePlans();
  const updateTenant = useUpdateTenant(tenantId);
  const createAdmin = useCreateTenantAdmin(tenantId);
  const { toast } = useToast();
  const [editOpen, setEditOpen] = useState(false);
  const [adminModalOpen, setAdminModalOpen] = useState(false);

  if (isLoading) return <Skeleton className="h-64 w-full" />;
  if (isError || !tenant) {
    return <EmptyState title="No se pudo cargar la empresa" description="Intenta de nuevo en unos momentos." />;
  }

  const planName = plans?.items.find((p) => p.id === tenant.plan_id)?.name ?? '—';

  return (
    <div>
      <PageHeader
        title={tenant.name}
        description={tenant.legal_name ?? undefined}
        actions={
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => setAdminModalOpen(true)}>
              <UserPlus className="h-4 w-4" aria-hidden />
              Crear administrador
            </Button>
            <Button onClick={() => setEditOpen(true)}>
              <Pencil className="h-4 w-4" aria-hidden />
              Editar
            </Button>
          </div>
        }
      />

      <div className="grid gap-4 rounded-lg border border-slate-200 bg-white p-5 sm:grid-cols-2 lg:grid-cols-3">
        <div>
          <p className="text-xs font-medium tracking-wide text-slate-500 uppercase">Plan</p>
          <p className="mt-1 text-sm text-slate-800">{planName}</p>
        </div>
        <div>
          <p className="text-xs font-medium tracking-wide text-slate-500 uppercase">Estado</p>
          <p className="mt-1">
            <Badge tone={STATUS_TONE[tenant.status]}>{TENANT_STATUS_LABELS[tenant.status]}</Badge>
          </p>
        </div>
        <div>
          <p className="text-xs font-medium tracking-wide text-slate-500 uppercase">Vencimiento de suscripción</p>
          <p className="mt-1 text-sm text-slate-800">{formatDate(tenant.subscription_expires_at)}</p>
        </div>
        <div>
          <p className="text-xs font-medium tracking-wide text-slate-500 uppercase">Alta</p>
          <p className="mt-1 text-sm text-slate-800">{formatDate(tenant.created_at)}</p>
        </div>
      </div>

      <p className="mt-4 text-xs text-slate-400">
        No hay endpoint para listar los administradores ya creados de esta empresa; usa "Crear administrador" para dar de alta uno
        nuevo.
      </p>

      <TenantFormModal
        open={editOpen}
        onClose={() => setEditOpen(false)}
        tenant={tenant}
        submitting={updateTenant.isPending}
        onSubmit={(values) =>
          updateTenant.mutate(
            {
              name: values.name,
              legal_name: values.legal_name,
              logo_url: values.logo_url,
              plan_id: values.plan_id,
              status: values.status,
              subscription_expires_at: values.subscription_expires_at,
              settings: values.settings,
            },
            {
              onSuccess: () => {
                toast('success', 'Empresa actualizada');
                setEditOpen(false);
              },
              onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo actualizar la empresa')),
            },
          )
        }
      />

      <TenantAdminFormModal
        open={adminModalOpen}
        onClose={() => setAdminModalOpen(false)}
        submitting={createAdmin.isPending}
        onSubmit={(payload) =>
          createAdmin.mutate(payload, {
            onSuccess: (user) => {
              toast('success', `Administrador "${user.email}" creado`);
              setAdminModalOpen(false);
            },
            onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo crear el administrador')),
          })
        }
      />
    </div>
  );
}
