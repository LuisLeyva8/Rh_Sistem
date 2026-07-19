import { Maximize } from 'lucide-react';
import { useRef, useState } from 'react';
import { Navigate } from 'react-router-dom';
import { apiErrorMessage } from '../../../api/client';
import { getPortalSession } from '../../../api/portalClient';
import { Button } from '../../../shared/components/Button';
import { Skeleton } from '../../../shared/components/Skeleton';
import { useToast } from '../../../shared/components/Toast';
import { Countdown } from '../components/Countdown';
import { DeviceCheckGate } from '../components/DeviceCheckGate';
import { QuestionRenderer } from '../components/QuestionRenderer';
import { requestFullscreen, useProctoring } from '../hooks/useProctoring';
import { useProctoringMedia } from '../hooks/useProctoringMedia';
import { useSubmitTechnicalExamAnswers, useTechnicalExamView } from '../hooks/useTechnicalExamPortal';
import { PortalLayout } from '../PortalLayout';

export function TechnicalExamPage() {
  const session = getPortalSession();
  const { data: view, isLoading, isError } = useTechnicalExamView();
  const submit = useSubmitTechnicalExamAnswers();
  const { toast } = useToast();
  const [started, setStarted] = useState(false);
  const [stream, setStream] = useState<MediaStream | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [done, setDone] = useState(false);
  const deadlineRef = useRef<number | null>(null);

  useProctoring(started);
  useProctoringMedia(started, stream);

  if (!session) return <Navigate to="/portal/expired" replace />;

  if (started && view?.time_limit_minutes != null && deadlineRef.current == null) {
    deadlineRef.current = Date.now() + view.time_limit_minutes * 60_000;
  }

  const submitAnswers = () => {
    submit.mutate(
      { answers },
      {
        onSuccess: () => setDone(true),
        onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo enviar el examen')),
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
          No pudimos cargar tu examen. Intenta recargar la página.
        </div>
      )}

      {view && (done || alreadyDone) && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-6 text-center">
          <h1 className="text-lg font-semibold text-emerald-800">¡Gracias, {session.candidateName}!</h1>
          <p className="mt-2 text-sm text-emerald-700">
            Tu examen técnico quedó registrado. El equipo de Recursos Humanos revisará tus resultados.
          </p>
        </div>
      )}

      {view && !started && !done && !alreadyDone && (
        <div className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-6 text-center">
          <h1 className="text-lg font-semibold text-slate-800">{view.exam_title}</h1>
          {view.time_limit_minutes != null && (
            <p className="mt-2 text-sm text-slate-500">Tendrás {view.time_limit_minutes} minutos una vez que inicies.</p>
          )}
          <p className="mt-2 text-xs text-slate-400">
            Durante el examen se supervisa la sesión (cambios de pestaña, salida de pantalla completa, cámara y
            micrófono). Evita salir de esta página hasta terminar.
          </p>
          <div className="mt-4">
            <DeviceCheckGate onStreamReady={setStream}>
              <Button
                className="mt-4"
                onClick={() => {
                  requestFullscreen();
                  setStarted(true);
                }}
              >
                <Maximize className="h-4 w-4" aria-hidden />
                Comenzar examen
              </Button>
            </DeviceCheckGate>
          </div>
        </div>
      )}

      {view && started && !done && !alreadyDone && (
        <div className="space-y-4">
          <div className="flex items-start justify-between gap-2 rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-4">
            <h1 className="text-lg font-semibold text-slate-800">{view.exam_title}</h1>
            {deadlineRef.current != null && <Countdown deadline={deadlineRef.current} onExpire={submitAnswers} />}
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
