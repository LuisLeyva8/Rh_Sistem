import { useState } from 'react';
import { Pagination } from '../../../shared/components/Pagination';
import { JobCard } from '../components/JobCard';
import { JobFilters } from '../components/JobFilters';
import { usePublicJobs } from '../hooks/usePublicJobs';
import { PublicLayout } from '../PublicLayout';
import type { PublicJobFilters } from '../types';

const PAGE_SIZE = 12;

export function JobBoardPage() {
  const [filters, setFilters] = useState<PublicJobFilters>({ page: 1, size: PAGE_SIZE });
  const { data, isLoading, isError } = usePublicJobs(filters);

  return (
    <PublicLayout>
      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
        <h1 className="text-2xl font-bold text-slate-900">Vacantes disponibles</h1>
        <p className="mt-1 text-slate-500">
          {data ? `${data.total} vacante${data.total === 1 ? '' : 's'} activa${data.total === 1 ? '' : 's'}` : 'Buscando…'}
        </p>

        <div className="mt-6">
          <JobFilters value={filters} onChange={setFilters} />
        </div>

        {isLoading && (
          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {Array.from({ length: 6 }, (_, i) => (
              <div key={i} className="h-40 animate-pulse rounded-xl bg-slate-100" />
            ))}
          </div>
        )}

        {isError && (
          <p className="mt-8 text-center text-slate-500">
            No pudimos cargar las vacantes. Intenta de nuevo en unos momentos.
          </p>
        )}

        {data && data.items.length === 0 && (
          <p className="mt-8 text-center text-slate-500">
            Ninguna vacante coincide con tu búsqueda. Prueba con otros filtros.
          </p>
        )}

        {data && data.items.length > 0 && (
          <>
            <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {data.items.map((job) => (
                <JobCard key={job.id} job={job} />
              ))}
            </div>
            <div className="mt-8">
              <Pagination
                page={filters.page}
                size={PAGE_SIZE}
                total={data.total}
                onPageChange={(page) => setFilters((prev) => ({ ...prev, page }))}
              />
            </div>
          </>
        )}
      </div>
    </PublicLayout>
  );
}
