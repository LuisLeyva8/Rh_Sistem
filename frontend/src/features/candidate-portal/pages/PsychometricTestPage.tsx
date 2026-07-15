import { useRef, useState } from 'react';
import { Navigate } from 'react-router-dom';
import { apiErrorMessage } from '../../../api/client';
import { getPortalSession } from '../../../api/portalClient';
import { Button } from '../../../shared/components/Button';
import { Skeleton } from '../../../shared/components/Skeleton';
import { useToast } from '../../../shared/components/Toast';
import { Countdown } from '../components/Countdown';
import { QuestionRenderer } from '../components/QuestionRenderer';
import { usePsychometricView, useSubmitPsychometricAnswers } from '../hooks/usePsychometricPortal';
import { PortalLayout } from '../PortalLayout';

export function PsychometricTestPage() {
  const session = getPortalSession();
  const { data: view, isLoading, isError } = usePsychometricView();
  const submit = useSubmitPsychometricAnswers();
  const { toast } = useToast();
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [done, setDone] = useState(false);
  const deadlineRef = useRef<number | null>(null);

  if (!session) return <Navigate to="/portal/expired" replace />;

  if (view?.time_limit_minutes != null && deadlineRef.current == null) {
    deadlineRef.current = Date.now() + view.time_limit_minutes * 60_000;
  }

  const submitAnswers = () => {
    submit.mutate(
      { answers },
      {
        onSuccess: () => setDone(true),
        onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo enviar la prueba')),
      },
    );
  };

  const alreadyDone = view && view.status !== 'pending';

  return (
    <PortalLayout>
      {isLoading && (
        <div className="space-y-3">
          <Skeleton className="h-6 w-2/3" />
          <Skeleton className="h-40 w-full" />
        </div>
      )}

      {isError && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-5 text-center text-sm text-red-700">
          No pudimos cargar tu prueba. Intenta recargar la página.
        </div>
      )}

      {view && (done || alreadyDone) && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-6 text-center">
          <h1 className="text-lg font-semibold text-emerald-800">¡Gracias, {session.candidateName}!</h1>
          <p className="mt-2 text-sm text-emerald-700">
            Tu prueba psicométrica quedó registrada. El equipo de Recursos Humanos revisará tus resultados.
          </p>
        </div>
      )}

      {view && !done && !alreadyDone && (
        <div className="space-y-4">
          <div className="flex items-start justify-between gap-2 rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-4">
            <div>
              <h1 className="text-lg font-semibold text-slate-800">{view.test_name}</h1>
              {view.instructions && <p className="mt-1 text-sm text-slate-500">{view.instructions}</p>}
            </div>
            {deadlineRef.current != null && (
              <Countdown deadline={deadlineRef.current} onExpire={submitAnswers} />
            )}
          </div>

          {(view.questions ?? []).map((question, index) => {
            const qid = String(question.id ?? index);
            return (
              <QuestionRenderer
                key={qid}
                question={question}
                index={index}
                value={answers[qid] ?? ''}
                onChange={(value) => setAnswers((current) => ({ ...current, [qid]: value }))}
              />
            );
          })}

          <Button className="w-full" loading={submit.isPending} onClick={submitAnswers}>
            Enviar respuestas
          </Button>
        </div>
      )}
    </PortalLayout>
  );
}
