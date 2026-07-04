import { Plus } from 'lucide-react';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import type { TestRead } from '../../../api/types';
import { Badge } from '../../../shared/components/Badge';
import { Button } from '../../../shared/components/Button';
import { EmptyState } from '../../../shared/components/EmptyState';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Pagination } from '../../../shared/components/Pagination';
import { TableSkeleton } from '../../../shared/components/Skeleton';
import { Table, type Column } from '../../../shared/components/Table';
import { formatDate } from '../../../shared/utils/labels';
import { usePsychometricTestList, type TestScope } from '../hooks/usePsychometricTests';

const PAGE_SIZE = 20;

interface TestListPageProps {
  scope: TestScope;
  title: string;
  description: string;
  basePath: string;
}

export function TestListPage({ scope, title, description, basePath }: TestListPageProps) {
  const navigate = useNavigate();
  const [page, setPage] = useState(1);
  const { data, isLoading, isError } = usePsychometricTestList(scope, page, PAGE_SIZE);

  const columns: Column<TestRead>[] = [
    {
      header: 'Prueba',
      cell: (t) => (
        <div>
          <p className="font-medium text-slate-800">{t.name}</p>
          {t.description && <p className="text-xs text-slate-500">{t.description}</p>}
        </div>
      ),
    },
    { header: 'Tiempo límite', cell: (t) => (t.time_limit_minutes != null ? `${t.time_limit_minutes} min` : 'Sin límite') },
    { header: 'Estado', cell: (t) => <Badge tone={t.is_active ? 'green' : 'slate'}>{t.is_active ? 'Activa' : 'Inactiva'}</Badge> },
    { header: 'Creada', cell: (t) => formatDate(t.created_at) },
  ];

  return (
    <div>
      <PageHeader
        title={title}
        description={description}
        actions={
          <Button onClick={() => navigate(`${basePath}/new`)}>
            <Plus className="h-4 w-4" aria-hidden />
            Nueva prueba
          </Button>
        }
      />

      {isLoading && <TableSkeleton cols={4} />}
      {isError && (
        <EmptyState title="No se pudieron cargar las pruebas" description="Verifica tu conexión o intenta de nuevo." />
      )}
      {data && data.items.length === 0 && (
        <EmptyState
          title="Sin pruebas"
          description="Crea tu primera prueba psicométrica."
          action={
            <Button onClick={() => navigate(`${basePath}/new`)}>
              <Plus className="h-4 w-4" aria-hidden />
              Nueva prueba
            </Button>
          }
        />
      )}
      {data && data.items.length > 0 && (
        <>
          <Table columns={columns} rows={data.items} rowKey={(t) => t.id} onRowClick={(t) => navigate(`${basePath}/${t.id}`)} />
          <Pagination page={page} size={PAGE_SIZE} total={data.total} onPageChange={setPage} />
        </>
      )}
    </div>
  );
}
