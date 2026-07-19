import { Plus } from 'lucide-react';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiErrorMessage } from '../../../api/client';
import type { TenantRead } from '../../../api/types';
import { Badge } from '../../../shared/components/Badge';
import { Button } from '../../../shared/components/Button';
import { EmptyState } from '../../../shared/components/EmptyState';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Pagination } from '../../../shared/components/Pagination';
import { TableSkeleton } from '../../../shared/components/Skeleton';
import { Table, type Column } from '../../../shared/components/Table';
import { useToast } from '../../../shared/components/Toast';
import { formatDate, TENANT_STATUS_LABELS } from '../../../shared/utils/labels';
import { usePlans } from '../../plans/hooks/usePlans';
import { TenantFormModal } from '../components/TenantFormModal';
import { uploadTenantLogo, useCreateTenant, useTenants } from '../hooks/useTenants';

const PAGE_SIZE = 20;

const STATUS_TONE: Record<TenantRead['status'], 'green' | 'amber' | 'red' | 'slate'> = {
  active: 'green',
  suspended: 'amber',
  blocked_payment: 'red',
  cancelled: 'slate',
};

export function TenantListPage() {
  const navigate = useNavigate();
  const [page, setPage] = useState(1);
  const { data, isLoading, isError } = useTenants(page, PAGE_SIZE);
  const { data: plans } = usePlans();
  const createTenant = useCreateTenant();
  const { toast } = useToast();
  const [modalOpen, setModalOpen] = useState(false);

  const planName = (planId: string) => plans?.items.find((p) => p.id === planId)?.name ?? '—';

  const columns: Column<TenantRead>[] = [
    { header: 'Empresa', cell: (t) => <p className="font-medium text-slate-800">{t.name}</p> },
    { header: 'Plan', cell: (t) => planName(t.plan_id) },
    { header: 'Estado', cell: (t) => <Badge tone={STATUS_TONE[t.status]}>{TENANT_STATUS_LABELS[t.status]}</Badge> },
    { header: 'Vence', cell: (t) => formatDate(t.subscription_expires_at) },
    { header: 'Alta', cell: (t) => formatDate(t.created_at) },
  ];

  return (
    <div>
      <PageHeader
        title="Empresas"
        description="Tenants dados de alta en la plataforma"
        actions={
          <Button onClick={() => setModalOpen(true)}>
            <Plus className="h-4 w-4" aria-hidden />
            Nueva empresa
          </Button>
        }
      />

      {isLoading && <TableSkeleton cols={5} />}
      {isError && <EmptyState title="No se pudieron cargar las empresas" description="Intenta de nuevo en unos momentos." />}
      {data && data.items.length === 0 && (
        <EmptyState
          title="Sin empresas"
          description="Crea la primera empresa."
          action={
            <Button onClick={() => setModalOpen(true)}>
              <Plus className="h-4 w-4" aria-hidden />
              Nueva empresa
            </Button>
          }
        />
      )}
      {data && data.items.length > 0 && (
        <>
          <Table columns={columns} rows={data.items} rowKey={(t) => t.id} onRowClick={(t) => navigate(`/admin/tenants/${t.id}`)} />
          <Pagination page={page} size={PAGE_SIZE} total={data.total} onPageChange={setPage} />
        </>
      )}

      <TenantFormModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        submitting={createTenant.isPending}
        onSubmit={(values, logoFile) =>
          createTenant.mutate(
            {
              name: values.name,
              legal_name: values.legal_name,
              logo_url: null,
              primary_color: values.primary_color,
              secondary_color: values.secondary_color,
              // Personalización visual se ajusta luego desde la edición del
              // tenant; al alta se crea con los mismos valores por defecto
              // que usa el backend.
              theme_style: 'minimalism',
              text_size: 'medium',
              plan_id: values.plan_id,
              subscription_expires_at: values.subscription_expires_at,
              settings: values.settings,
            },
            {
              onSuccess: async (tenant) => {
                if (logoFile) {
                  try {
                    await uploadTenantLogo(tenant.id, logoFile);
                  } catch (error) {
                    toast('error', apiErrorMessage(error, 'Empresa creada, pero no se pudo subir el logo'));
                  }
                }
                toast('success', 'Empresa creada');
                setModalOpen(false);
                navigate(`/admin/tenants/${tenant.id}`);
              },
              onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo crear la empresa')),
            },
          )
        }
      />
    </div>
  );
}
