import { KeyRound, Pencil, Plus, RotateCcw, UserX } from 'lucide-react';
import { useMemo, useState } from 'react';
import { apiErrorMessage } from '../../../api/client';
import { ROLE_LABELS, type AppRole } from '../../../auth/roles';
import type { PasswordReset, UserCreate, UserRead, UserUpdate } from '../../../api/types';
import { Badge } from '../../../shared/components/Badge';
import { Button } from '../../../shared/components/Button';
import { EmptyState } from '../../../shared/components/EmptyState';
import { SelectField } from '../../../shared/components/FormField';
import { ConfirmDialog } from '../../../shared/components/Modal';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Pagination } from '../../../shared/components/Pagination';
import { TableSkeleton } from '../../../shared/components/Skeleton';
import { Table, type Column } from '../../../shared/components/Table';
import { useToast } from '../../../shared/components/Toast';
import { USER_STATUS_LABELS, formatDate } from '../../../shared/utils/labels';
import { toOptions } from '../../candidates/types';
import { EditUserModal } from '../components/EditUserModal';
import { ResetPasswordModal } from '../components/ResetPasswordModal';
import { UserFormModal } from '../components/UserFormModal';
import {
  useCreateUser,
  useDeactivateUser,
  useResetPassword,
  useSetUserStatus,
  useUpdateUser,
  useUsers,
} from '../hooks/useUsers';

const PAGE_SIZE = 20;

const EDITABLE_ROLE_OPTIONS = [
  { value: 'rh', label: ROLE_LABELS.rh },
  { value: 'interviewer', label: ROLE_LABELS.interviewer },
];

const ROLE_TONE: Record<AppRole, 'indigo' | 'sky' | 'green' | 'slate'> = {
  super_admin: 'indigo',
  tenant_admin: 'indigo',
  rh: 'sky',
  interviewer: 'green',
};

function EditAction({ user, onEdit }: { user: UserRead; onEdit: (user: UserRead) => void }) {
  return (
    <Button size="sm" variant="ghost" onClick={() => onEdit(user)} aria-label="Editar usuario">
      <Pencil className="h-4 w-4" aria-hidden />
    </Button>
  );
}

export function UserListPage() {
  const [page, setPage] = useState(1);
  const [roleFilter, setRoleFilter] = useState<AppRole | ''>('');
  const { data, isLoading, isError } = useUsers(page, PAGE_SIZE);
  const { toast } = useToast();

  const [createOpen, setCreateOpen] = useState(false);
  const createUser = useCreateUser();

  const [editing, setEditing] = useState<UserRead | undefined>(undefined);
  const updateUser = useUpdateUser(editing?.id ?? '');

  const [resettingFor, setResettingFor] = useState<UserRead | undefined>(undefined);
  const resetPassword = useResetPassword(resettingFor?.id ?? '');

  const [deactivateTarget, setDeactivateTarget] = useState<UserRead | null>(null);
  const deactivateUser = useDeactivateUser();
  const reactivateUser = useSetUserStatus();

  const rows = useMemo(() => {
    const items = data?.items ?? [];
    return roleFilter ? items.filter((u) => u.role === roleFilter) : items;
  }, [data, roleFilter]);

  const columns: Column<UserRead>[] = [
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
          <Button size="sm" variant="ghost" onClick={() => setResettingFor(u)} aria-label="Restablecer contraseña">
            <KeyRound className="h-4 w-4" aria-hidden />
          </Button>
          <EditAction user={u} onEdit={setEditing} />
          {u.status === 'active' ? (
            <Button size="sm" variant="ghost" onClick={() => setDeactivateTarget(u)} aria-label="Desactivar usuario">
              <UserX className="h-4 w-4" aria-hidden />
            </Button>
          ) : u.deactivated_by === 'super_admin' ? (
            <Button
              size="sm"
              variant="ghost"
              disabled
              title="Solo el super administrador puede reactivar a este usuario"
              aria-label="Reactivar usuario (bloqueado: desactivado por super administrador)"
            >
              <RotateCcw className="h-4 w-4" aria-hidden />
            </Button>
          ) : (
            <Button
              size="sm"
              variant="ghost"
              loading={reactivateUser.isPending && reactivateUser.variables?.userId === u.id}
              onClick={() =>
                reactivateUser.mutate(
                  { userId: u.id, payload: { status: 'active' } },
                  {
                    onSuccess: () => toast('success', 'Usuario reactivado'),
                    onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo reactivar')),
                  },
                )
              }
              aria-label="Reactivar usuario"
            >
              <RotateCcw className="h-4 w-4" aria-hidden />
            </Button>
          )}
        </div>
      ),
      className: 'text-right',
    },
  ];

  return (
    <div>
      <PageHeader
        title="Usuarios"
        description="Personal operativo del tenant (RH y entrevistadores)"
        actions={
          <Button onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4" aria-hidden />
            Nuevo usuario
          </Button>
        }
      />

      <div className="mb-4 max-w-xs">
        <SelectField
          label="Filtrar por rol"
          placeholder="Todos"
          options={toOptions(ROLE_LABELS)}
          value={roleFilter}
          onChange={(event) => setRoleFilter(event.target.value as AppRole | '')}
        />
      </div>

      {isLoading && <TableSkeleton cols={5} />}
      {isError && <EmptyState title="No se pudieron cargar los usuarios" description="Intenta de nuevo en unos momentos." />}
      {data && rows.length === 0 && (
        <EmptyState
          title="Sin usuarios"
          description="Crea el primer usuario operativo."
          action={
            <Button onClick={() => setCreateOpen(true)}>
              <Plus className="h-4 w-4" aria-hidden />
              Nuevo usuario
            </Button>
          }
        />
      )}
      {data && rows.length > 0 && (
        <>
          <Table columns={columns} rows={rows} rowKey={(u) => u.id} />
          <Pagination page={page} size={PAGE_SIZE} total={data.total} onPageChange={setPage} />
        </>
      )}

      <UserFormModal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        submitting={createUser.isPending}
        onSubmit={(payload: UserCreate) =>
          createUser.mutate(payload, {
            onSuccess: () => {
              toast('success', 'Usuario creado');
              setCreateOpen(false);
            },
            onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo crear el usuario')),
          })
        }
      />

      <EditUserModal
        open={Boolean(editing)}
        onClose={() => setEditing(undefined)}
        user={editing}
        roleOptions={EDITABLE_ROLE_OPTIONS}
        submitting={updateUser.isPending}
        onSubmit={(payload: UserUpdate) =>
          updateUser.mutate(payload, {
            onSuccess: () => {
              toast('success', 'Usuario actualizado');
              setEditing(undefined);
            },
            onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo actualizar')),
          })
        }
      />

      <ResetPasswordModal
        open={Boolean(resettingFor)}
        onClose={() => setResettingFor(undefined)}
        user={resettingFor}
        submitting={resetPassword.isPending}
        onSubmit={(payload: PasswordReset) =>
          resetPassword.mutate(payload, {
            onSuccess: () => {
              toast('success', 'Contraseña restablecida');
              setResettingFor(undefined);
            },
            onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo restablecer la contraseña')),
          })
        }
      />

      <ConfirmDialog
        open={Boolean(deactivateTarget)}
        onClose={() => setDeactivateTarget(null)}
        onConfirm={() =>
          deactivateTarget &&
          deactivateUser.mutate(deactivateTarget.id, {
            onSuccess: () => {
              toast('success', 'Usuario desactivado');
              setDeactivateTarget(null);
            },
            onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo desactivar')),
          })
        }
        title="Desactivar usuario"
        message={`"${deactivateTarget?.full_name}" no podrá iniciar sesión hasta ser reactivado.`}
        confirmLabel="Desactivar"
        destructive
        loading={deactivateUser.isPending}
      />
    </div>
  );
}
