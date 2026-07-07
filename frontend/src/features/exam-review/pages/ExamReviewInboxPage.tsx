import { useState } from 'react';
import type { PendingReviewResultRead } from '../../../api/types';
import { EmptyState } from '../../../shared/components/EmptyState';
import { PageHeader } from '../../../shared/components/PageHeader';
import { TableSkeleton } from '../../../shared/components/Skeleton';
import { Table, type Column } from '../../../shared/components/Table';
import { formatDateTime } from '../../../shared/utils/labels';
import { ManualGradingModal } from '../components/ManualGradingModal';
import { usePendingExamReviews } from '../hooks/useExamReview';

export function ExamReviewInboxPage() {
  const { data, isLoading, isError } = usePendingExamReviews();
  const [selected, setSelected] = useState<PendingReviewResultRead | null>(null);

  const columns: Column<PendingReviewResultRead>[] = [
    { header: 'Candidato', cell: (result) => result.candidate_name },
    { header: 'Examen', cell: (result) => result.exam_title },
    { header: 'Enviado', cell: (result) => (result.submitted_at ? formatDateTime(result.submitted_at) : '—') },
  ];

  return (
    <div>
      <PageHeader
        title="Revisión manual de exámenes"
        description="Resultados con preguntas abiertas que requieren calificación humana"
      />

      {isLoading && <TableSkeleton cols={3} />}
      {isError && (
        <EmptyState title="No se pudo cargar la bandeja" description="Intenta de nuevo en unos momentos." />
      )}
      {data && data.length === 0 && (
        <EmptyState title="Sin pendientes" description="No hay exámenes esperando calificación manual." />
      )}
      {data && data.length > 0 && (
        <Table columns={columns} rows={data} rowKey={(result) => result.id} onRowClick={setSelected} />
      )}

      <ManualGradingModal result={selected} onClose={() => setSelected(null)} />
    </div>
  );
}
