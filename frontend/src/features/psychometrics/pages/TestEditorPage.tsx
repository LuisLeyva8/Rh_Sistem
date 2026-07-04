import { ArrowLeft } from 'lucide-react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { apiErrorMessage } from '../../../api/client';
import { Badge } from '../../../shared/components/Badge';
import { Button } from '../../../shared/components/Button';
import { EmptyState } from '../../../shared/components/EmptyState';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Skeleton } from '../../../shared/components/Skeleton';
import { useToast } from '../../../shared/components/Toast';
import { TestForm } from '../components/TestForm';
import {
  useCreatePsychometricTest,
  usePsychometricTest,
  useUpdatePsychometricTest,
  type TestScope,
} from '../hooks/usePsychometricTests';

interface TestEditorPageProps {
  scope: TestScope;
  basePath: string;
}

export function TestEditorPage({ scope, basePath }: TestEditorPageProps) {
  const { testId } = useParams();
  const isNew = !testId || testId === 'new';
  const navigate = useNavigate();
  const { toast } = useToast();

  const { data: test, isLoading } = usePsychometricTest(scope, isNew ? '' : testId!);
  const createTest = useCreatePsychometricTest(scope);
  const updateTest = useUpdatePsychometricTest(scope, testId ?? '');

  if (!isNew && isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-1/3" />
        <Skeleton className="h-96 w-full" />
      </div>
    );
  }

  if (!isNew && !test) {
    return (
      <EmptyState
        title="Prueba no encontrada"
        description="Puede que haya sido eliminada o que no tengas acceso a ella."
        action={
          <Link to={basePath}>
            <span className="text-sm text-indigo-600 hover:underline">Volver al listado</span>
          </Link>
        }
      />
    );
  }

  return (
    <div>
      <Link to={basePath} className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700">
        <ArrowLeft className="h-4 w-4" aria-hidden />
        Volver
      </Link>
      <PageHeader
        title={isNew ? 'Nueva prueba psicométrica' : test!.name}
        actions={
          !isNew && test ? (
            <>
              <Badge tone={test.is_active ? 'green' : 'slate'}>{test.is_active ? 'Activa' : 'Inactiva'}</Badge>
              <Button
                variant="secondary"
                loading={updateTest.isPending}
                onClick={() =>
                  updateTest.mutate(
                    { is_active: !test.is_active },
                    {
                      onSuccess: () => toast('success', test.is_active ? 'Prueba desactivada' : 'Prueba activada'),
                      onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo cambiar el estado')),
                    },
                  )
                }
              >
                {test.is_active ? 'Desactivar' : 'Activar'}
              </Button>
            </>
          ) : undefined
        }
      />
      <TestForm
        test={test}
        submitting={createTest.isPending || updateTest.isPending}
        onCancel={() => navigate(basePath)}
        onSubmit={(payload) => {
          if (isNew) {
            createTest.mutate(payload, {
              onSuccess: (created) => {
                toast('success', 'Prueba creada');
                navigate(`${basePath}/${created.id}`);
              },
              onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo crear la prueba')),
            });
          } else {
            updateTest.mutate(payload, {
              onSuccess: () => toast('success', 'Prueba actualizada'),
              onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo actualizar la prueba')),
            });
          }
        }}
      />
    </div>
  );
}
