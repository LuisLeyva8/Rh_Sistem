import { ArrowLeft } from 'lucide-react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { apiErrorMessage } from '../../../api/client';
import type { VacancyCreate } from '../../../api/types';
import { EmptyState } from '../../../shared/components/EmptyState';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Skeleton } from '../../../shared/components/Skeleton';
import { useToast } from '../../../shared/components/Toast';
import { VacancyForm } from '../components/VacancyForm';
import { useCreateVacancy, useUpdateVacancy, useVacancy } from '../hooks/useVacancies';

export function VacancyCreatePage() {
  const navigate = useNavigate();
  const { toast } = useToast();
  const createVacancy = useCreateVacancy();

  const handleSubmit = (payload: VacancyCreate) => {
    createVacancy.mutate(payload, {
      onSuccess: (vacancy) => {
        toast('success', 'Vacante creada');
        navigate(`/vacancies/${vacancy.id}`);
      },
      onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo crear la vacante')),
    });
  };

  return (
    <div className="mx-auto max-w-3xl">
      <Link
        to="/vacancies"
        className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden />
        Vacantes
      </Link>
      <PageHeader title="Nueva vacante" description="Los campos con * son obligatorios" />
      <VacancyForm
        onSubmit={handleSubmit}
        submitting={createVacancy.isPending}
        onCancel={() => navigate('/vacancies')}
      />
    </div>
  );
}

export function VacancyEditPage() {
  const { vacancyId = '' } = useParams();
  const navigate = useNavigate();
  const { toast } = useToast();
  const { data: vacancy, isLoading, isError } = useVacancy(vacancyId);
  const updateVacancy = useUpdateVacancy(vacancyId);

  const handleSubmit = (payload: VacancyCreate) => {
    updateVacancy.mutate(payload, {
      onSuccess: () => {
        toast('success', 'Cambios guardados');
        navigate(`/vacancies/${vacancyId}`);
      },
      onError: (error) => toast('error', apiErrorMessage(error, 'No se pudieron guardar los cambios')),
    });
  };

  if (isLoading) {
    return (
      <div className="mx-auto max-w-3xl space-y-4">
        <Skeleton className="h-8 w-1/3" />
        <Skeleton className="h-96 w-full" />
      </div>
    );
  }

  if (isError || !vacancy) {
    return <EmptyState title="Vacante no encontrada" />;
  }

  return (
    <div className="mx-auto max-w-3xl">
      <Link
        to={`/vacancies/${vacancyId}`}
        className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden />
        {vacancy.title}
      </Link>
      <PageHeader title="Editar vacante" />
      <VacancyForm
        vacancy={vacancy}
        onSubmit={handleSubmit}
        submitting={updateVacancy.isPending}
        onCancel={() => navigate(`/vacancies/${vacancyId}`)}
      />
    </div>
  );
}
