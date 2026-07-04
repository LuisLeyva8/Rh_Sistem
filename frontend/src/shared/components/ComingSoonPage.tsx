import { Construction } from 'lucide-react';
import { EmptyState } from './EmptyState';
import { PageHeader } from './PageHeader';

/** Placeholder para módulos aún no construidos (la ruta y el guard ya existen). */
export function ComingSoonPage({ title }: { title: string }) {
  return (
    <div>
      <PageHeader title={title} />
      <EmptyState
        icon={<Construction className="h-10 w-10" aria-hidden />}
        title="Módulo en construcción"
        description="Esta sección está planificada y su ruta ya está protegida por rol; la funcionalidad llega en una fase próxima."
      />
    </div>
  );
}
