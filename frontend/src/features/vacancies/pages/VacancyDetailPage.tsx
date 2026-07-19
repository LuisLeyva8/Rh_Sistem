import { ArrowLeft, CheckCircle2, Pencil, XCircle } from 'lucide-react';
import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { apiErrorMessage } from '../../../api/client';
import { useCurrentUser } from '../../../auth/AuthContext';
import { Badge } from '../../../shared/components/Badge';
import { Button } from '../../../shared/components/Button';
import { EmptyState } from '../../../shared/components/EmptyState';
import { ConfirmDialog } from '../../../shared/components/Modal';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Skeleton } from '../../../shared/components/Skeleton';
import { useToast } from '../../../shared/components/Toast';
import { formatDate, formatMoney } from '../../../shared/utils/labels';
import { JobApplicationsSection } from '../components/JobApplicationsSection';
import { VacancyExamsSection } from '../components/VacancyExamsSection';
import { VacancyStatusBadge } from '../components/VacancyStatusBadge';
import { useUpdateVacancy, useVacancy } from '../hooks/useVacancies';
import { CONTRACT_TYPE_LABELS, SENIORITY_LABELS, SOURCE_LABELS, WORK_MODE_LABELS } from '../types';

function Field({ label, value }: { label: string; value: string | number }) {
  return (
    <div>
      <dt className="text-xs font-medium tracking-wide text-slate-500 uppercase">{label}</dt>
      <dd className="mt-0.5 text-sm text-slate-800">{value}</dd>
    </div>
  );
}

export function VacancyDetailPage() {
  const { vacancyId = '' } = useParams();
  const navigate = useNavigate();
  const { toast } = useToast();
  const [confirmClose, setConfirmClose] = useState(false);

  const { data: vacancy, isLoading, isError } = useVacancy(vacancyId);
  const updateVacancy = useUpdateVacancy(vacancyId);
  const { role } = useCurrentUser();

  const publishVacancy = () => {
    updateVacancy.mutate(
      { status: 'open' },
      {
        onSuccess: () => toast('success', 'Vacante publicada'),
        onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo publicar la vacante')),
      },
    );
  };

  const closeVacancy = () => {
    updateVacancy.mutate(
      { status: 'closed' },
      {
        onSuccess: () => {
          toast('success', 'Vacante cerrada');
          setConfirmClose(false);
        },
        onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo cerrar la vacante')),
      },
    );
  };

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-1/3" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (isError || !vacancy) {
    return (
      <EmptyState
        title="Vacante no encontrada"
        description="Puede que haya sido eliminada o que no tengas acceso a ella."
        action={
          <Link to="/vacancies">
            <Button variant="secondary">Volver al listado</Button>
          </Link>
        }
      />
    );
  }

  const canClose = vacancy.status === 'open' || vacancy.status === 'paused';
  const canPublish = role === 'tenant_admin' && (vacancy.status === 'draft' || vacancy.status === 'paused');

  return (
    <div>
      <Link
        to="/vacancies"
        className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden />
        Vacantes
      </Link>

      <PageHeader
        title={vacancy.title}
        description={[vacancy.area, vacancy.department].filter(Boolean).join(' · ') || undefined}
        actions={
          <>
            <Button variant="secondary" onClick={() => navigate(`/vacancies/${vacancy.id}/edit`)}>
              <Pencil className="h-4 w-4" aria-hidden />
              Editar
            </Button>
            {canPublish && (
              <Button loading={updateVacancy.isPending} onClick={publishVacancy}>
                <CheckCircle2 className="h-4 w-4" aria-hidden />
                Publicar vacante
              </Button>
            )}
            {canClose && (
              <Button variant="danger" onClick={() => setConfirmClose(true)}>
                <XCircle className="h-4 w-4" aria-hidden />
                Cerrar vacante
              </Button>
            )}
          </>
        }
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
            <h2 className="mb-2 text-sm font-semibold text-slate-700">Descripción</h2>
            <p className="text-sm whitespace-pre-wrap text-slate-600">{vacancy.description}</p>
          </section>
          {vacancy.requirements && (
            <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
              <h2 className="mb-2 text-sm font-semibold text-slate-700">Requisitos</h2>
              <p className="text-sm whitespace-pre-wrap text-slate-600">{vacancy.requirements}</p>
            </section>
          )}
          {(vacancy.competencies.length > 0 || vacancy.technologies.length > 0) && (
            <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
              <h2 className="mb-3 text-sm font-semibold text-slate-700">Competencias y tecnologías</h2>
              <div className="flex flex-wrap gap-1.5">
                {vacancy.competencies.map((item) => (
                  <Badge key={`c-${item}`} tone="indigo">
                    {item}
                  </Badge>
                ))}
                {vacancy.technologies.map((item) => (
                  <Badge key={`t-${item}`} tone="sky">
                    {item}
                  </Badge>
                ))}
              </div>
            </section>
          )}
          {vacancy.is_public && <JobApplicationsSection vacancyId={vacancy.id} />}
          <VacancyExamsSection vacancyId={vacancy.id} />
        </div>

        <aside className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-700">Información</h2>
            <VacancyStatusBadge status={vacancy.status} />
          </div>
          <dl className="space-y-3">
            <Field label="Tipo de contratación" value={CONTRACT_TYPE_LABELS[vacancy.contract_type]} />
            <Field label="Modalidad" value={WORK_MODE_LABELS[vacancy.work_mode]} />
            <Field label="Nivel de experiencia" value={SENIORITY_LABELS[vacancy.seniority]} />
            <Field
              label="Salario"
              value={
                vacancy.salary_min == null && vacancy.salary_max == null
                  ? '—'
                  : `${formatMoney(vacancy.salary_min, vacancy.currency)} – ${formatMoney(vacancy.salary_max, vacancy.currency)}`
              }
            />
            <Field label="Posiciones" value={vacancy.positions_count} />
            <Field label="Origen" value={SOURCE_LABELS[vacancy.source]} />
            <Field label="Ubicación" value={vacancy.location ?? '—'} />
            <Field label="Bolsa de trabajo pública" value={vacancy.is_public ? 'Publicada' : 'No publicada'} />
            <Field label="Apertura" value={formatDate(vacancy.opens_at)} />
            <Field label="Cierre" value={formatDate(vacancy.closes_at)} />
            <Field label="Creada" value={formatDate(vacancy.created_at)} />
          </dl>
        </aside>
      </div>

      <ConfirmDialog
        open={confirmClose}
        onClose={() => setConfirmClose(false)}
        onConfirm={closeVacancy}
        title="Cerrar vacante"
        message={`Se cerrará la vacante "${vacancy.title}". Los candidatos en proceso no avanzarán más en el flujo. Esta acción se puede revertir editando el estado.`}
        confirmLabel="Cerrar vacante"
        destructive
        loading={updateVacancy.isPending}
      />
    </div>
  );
}
