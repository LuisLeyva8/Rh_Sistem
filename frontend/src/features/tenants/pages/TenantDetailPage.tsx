import { Pencil, RotateCcw, UserPlus, UserX } from 'lucide-react';
import { useState } from 'react';
import { useParams } from 'react-router-dom';
import type { UserRead, UserUpdate } from '../../../api/types';
import { apiErrorMessage } from '../../../api/client';
import { ROLE_LABELS, type AppRole } from '../../../auth/roles';
import { Badge } from '../../../shared/components/Badge';
import { Button } from '../../../shared/components/Button';
import { EmptyState } from '../../../shared/components/EmptyState';
import { ConfirmDialog } from '../../../shared/components/Modal';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Pagination } from '../../../shared/components/Pagination';
import { Skeleton, TableSkeleton } from '../../../shared/components/Skeleton';
import { Table, type Column } from '../../../shared/components/Table';
import { useToast } from '../../../shared/components/Toast';
import { formatDate, TENANT_STATUS_LABELS, USER_STATUS_LABELS } from '../../../shared/utils/labels';
import { EditUserModal } from '../../users/components/EditUserModal';
import { usePlans } from '../../plans/hooks/usePlans';
import { TenantAdminFormModal } from '../components/TenantAdminFormModal';
import { TenantFormModal } from '../components/TenantFormModal';
import {
  useCreateTenantAdmin,
  useDeactivateTenantUser,
  useSetTenantUserStatus,
  useTenant,
  useTenantUsers,
  useUpdateTenant,
  useUpdateTenantUser,
  useUploadTenantLogo,
} from '../hooks/useTenants';

const ROLE_TONE: Record<AppRole, 'indigo' | 'sky' | 'green' | 'slate'> = {
  super_admin: 'indigo',
  tenant_admin: 'indigo',
  rh: 'sky',
  interviewer: 'green',
};

const STAFF_ROLE_OPTIONS = [
  { value: 'tenant_admin', label: ROLE_LABELS.tenant_admin },
  { value: 'rh', label: ROLE_LABELS.rh },
  { value: 'interviewer', label: ROLE_LABELS.interviewer },
];

const STATUS_TONE: Record<string, 'green' | 'amber' | 'red' | 'slate'> = {
  active: 'green',
  suspended: 'amber',
  blocked_payment: 'red',
  cancelled: 'slate',
};

const STAFF_PAGE_SIZE = 20;

export function TenantDetailPage() {
  const { tenantId = '' } = useParams();
  const { data: tenant, isLoading, isError } = useTenant(tenantId);
  const { data: plans } = usePlans();
  const updateTenant = useUpdateTenant(tenantId);
  const uploadLogo = useUploadTenantLogo(tenantId);
  const createAdmin = useCreateTenantAdmin(tenantId);
  const { toast } = useToast();
  const [editOpen, setEditOpen] = useState(false);
  const [adminModalOpen, setAdminModalOpen] = useState(false);
  const [staffPage, setStaffPage] = useState(1);
  const { data: staff, isLoading: staffLoading } = useTenantUsers(tenantId, staffPage, STAFF_PAGE_SIZE);

  const [editingStaff, setEditingStaff] = useState<UserRead | undefined>(undefined);
  const updateStaff = useUpdateTenantUser(tenantId, editingStaff?.id ?? '');

  const [deactivateTarget, setDeactivateTarget] = useState<UserRead | null>(null);
  const deactivateStaff = useDeactivateTenantUser(tenantId);
  const reactivateStaff = useSetTenantUserStatus(tenantId);

  const staffColumns: Column<UserRead>[] = [
    {
      header: 'Usuario',
      cell: (u) => (
        <div>
          <p className="font-medium text-slate-800">{u.full_name}</p>
          <p className="text-xs text-slate-500">{u.email}</p>
        </div>
      ),
    },
    { header: 'Rol', cell: (u) => <Badge tone={ROLE_TONE[u.role]}>{ROLE_LABELS[u.role]}</Badge> },
    { header: 'Estado', cell: (u) => <Badge tone={u.status === 'active' ? 'green' : 'slate'}>{USER_STATUS_LABELS[u.status]}</Badge> },
    { header: 'Alta', cell: (u) => formatDate(u.created_at) },
    {
      header: '',
      cell: (u) => (
        <div className="flex items-center justify-end gap-1">
          <Button size="sm" variant="ghost" onClick={() => setEditingStaff(u)} aria-label="Editar personal">
            <Pencil className="h-4 w-4" aria-hidden />
          </Button>
          {u.status === 'active' ? (
            <Button size="sm" variant="ghost" onClick={() => setDeactivateTarget(u)} aria-label="Desactivar personal">
              <UserX className="h-4 w-4" aria-hidden />
            </Button>
          ) : (
            <Button
              size="sm"
              variant="ghost"
              loading={reactivateStaff.isPending && reactivateStaff.variables?.userId === u.id}
              onClick={() =>
                reactivateStaff.mutate(
                  { userId: u.id, payload: { status: 'active' } },
                  {
                    onSuccess: () => toast('success', 'Personal reactivado'),
                    onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo reactivar')),
                  },
                )
              }
              aria-label="Reactivar personal"
            >
              <RotateCcw className="h-4 w-4" aria-hidden />
            </Button>
          )}
        </div>
      ),
      className: 'text-right',
    },
  ];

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

      <div className="grid gap-4 rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5 sm:grid-cols-2 lg:grid-cols-3">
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

      <section className="mt-4 rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
        <h2 className="mb-3 text-sm font-semibold text-slate-700">Personal de la empresa</h2>
        {staffLoading && <TableSkeleton cols={5} />}
        {staff && staff.items.length === 0 && (
          <EmptyState
            title="Sin personal"
            description='Usa "Crear administrador" para dar de alta al primer administrador de esta empresa.'
          />
        )}
        {staff && staff.items.length > 0 && (
          <>
            <Table columns={staffColumns} rows={staff.items} rowKey={(u) => u.id} />
            <Pagination page={staffPage} size={STAFF_PAGE_SIZE} total={staff.total} onPageChange={setStaffPage} />
          </>
        )}
      </section>

      <TenantFormModal
        open={editOpen}
        onClose={() => setEditOpen(false)}
        tenant={tenant}
        submitting={updateTenant.isPending}
        onSubmit={(values, logoFile) =>
          updateTenant.mutate(
            {
              name: values.name,
              legal_name: values.legal_name,
              plan_id: values.plan_id,
              status: values.status,
              subscription_expires_at: values.subscription_expires_at,
              primary_color: values.primary_color,
              secondary_color: values.secondary_color,
              settings: values.settings,
            },
            {
              onSuccess: async () => {
                if (logoFile) {
                  try {
                    await uploadLogo.mutateAsync(logoFile);
                  } catch (error) {
                    toast('error', apiErrorMessage(error, 'Empresa actualizada, pero no se pudo subir el logo'));
                  }
                }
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

      <EditUserModal
        open={Boolean(editingStaff)}
        onClose={() => setEditingStaff(undefined)}
        user={editingStaff}
        roleOptions={STAFF_ROLE_OPTIONS}
        submitting={updateStaff.isPending}
        onSubmit={(payload: UserUpdate) =>
          updateStaff.mutate(payload, {
            onSuccess: () => {
              toast('success', 'Personal actualizado');
              setEditingStaff(undefined);
            },
            onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo actualizar')),
          })
        }
      />

      <ConfirmDialog
        open={Boolean(deactivateTarget)}
        onClose={() => setDeactivateTarget(null)}
        onConfirm={() =>
          deactivateTarget &&
          deactivateStaff.mutate(deactivateTarget.id, {
            onSuccess: () => {
              toast('success', 'Personal desactivado');
              setDeactivateTarget(null);
            },
            onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo desactivar')),
          })
        }
        title="Desactivar personal"
        message={`"${deactivateTarget?.full_name}" no podrá iniciar sesión hasta ser reactivado.`}
        confirmLabel="Desactivar"
        destructive
        loading={deactivateStaff.isPending}
      />
    </div>
  );
}
