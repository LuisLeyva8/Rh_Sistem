import { useState } from 'react';
import { Link } from 'react-router-dom';
import { apiErrorMessage } from '../../../api/client';
import type { InterviewRead } from '../../../api/types';
import { Badge } from '../../../shared/components/Badge';
import { Button } from '../../../shared/components/Button';
import { ConfirmDialog } from '../../../shared/components/Modal';
import { EmptyState } from '../../../shared/components/EmptyState';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Skeleton } from '../../../shared/components/Skeleton';
import { useToast } from '../../../shared/components/Toast';
import { formatDateTime } from '../../../shared/utils/labels';
import { useCandidate } from '../../candidates/hooks/useCandidates';
import { useVacancy } from '../../vacancies/hooks/useVacancies';
import { EvaluationModal } from '../components/EvaluationModal';
import {
  useCancelInterview,
  useInterviewEvaluations,
  useMarkInterviewNoShow,
  useMyEvaluation,
  useMyInterviews,
  useSubmitEvaluation,
  useUpdateEvaluation,
} from '../hooks/useMyInterviews';
import { INTERVIEW_KIND_LABELS, INTERVIEW_STATUS_LABELS, INTERVIEW_STATUS_TONES } from '../../candidates/types';

function InterviewRow({ interview }: { interview: InterviewRead }) {
  const { data: candidate } = useCandidate(interview.candidate_id);
  const { data: vacancy } = useVacancy(interview.vacancy_id);
  const { data: evaluations } = useInterviewEvaluations(interview.id);
  const { data: myEvaluation } = useMyEvaluation(interview.id);
  const submitEvaluation = useSubmitEvaluation(interview.id, interview.candidate_id);
  const updateEvaluation = useUpdateEvaluation(interview.id, interview.candidate_id);
  const cancel = useCancelInterview();
  const markNoShow = useMarkInterviewNoShow();
  const { toast } = useToast();
  const [evalOpen, setEvalOpen] = useState(false);
  const [confirmCancel, setConfirmCancel] = useState(false);

  const canAct = interview.status === 'scheduled';
  const hasEvaluation = (evaluations?.length ?? 0) > 0;

  return (
    <li className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-medium text-slate-800">
            {candidate ? (
              <Link to={`/candidates/${candidate.id}`} className="hover:underline">
                {candidate.full_name}
              </Link>
            ) : (
              '…'
            )}{' '}
            <span className="text-slate-400">·</span> {vacancy?.title ?? '…'}
          </p>
          <p className="mt-0.5 text-sm text-slate-500">
            {INTERVIEW_KIND_LABELS[interview.kind]} · {formatDateTime(interview.scheduled_at)} · {interview.duration_minutes} min
          </p>
          {(interview.location || interview.meeting_url) && (
            <p className="mt-0.5 text-xs text-slate-400">{interview.location || interview.meeting_url}</p>
          )}
        </div>
        <Badge tone={INTERVIEW_STATUS_TONES[interview.status]}>{INTERVIEW_STATUS_LABELS[interview.status]}</Badge>
      </div>

      <div className="mt-3 flex flex-wrap gap-2">
        <Button
          size="sm"
          variant={hasEvaluation ? 'secondary' : 'primary'}
          onClick={() => setEvalOpen(true)}
        >
          {hasEvaluation ? 'Ver / agregar evaluación' : 'Evaluar'}
        </Button>
        {canAct && (
          <>
            <Button
              size="sm"
              variant="secondary"
              loading={markNoShow.isPending}
              onClick={() =>
                markNoShow.mutate(interview.id, {
                  onSuccess: () => toast('success', 'Marcada como no presentado'),
                  onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo actualizar')),
                })
              }
            >
              No se presentó
            </Button>
            <Button size="sm" variant="danger" onClick={() => setConfirmCancel(true)}>
              Cancelar
            </Button>
          </>
        )}
      </div>

      {hasEvaluation && (
        <ul className="mt-3 space-y-2 border-t border-slate-100 pt-3">
          {evaluations!.map((ev) => (
            <li key={ev.id} className="text-sm text-slate-600">
              <p>
                Puntaje general: <span className="font-medium">{ev.overall_score}</span> · {ev.recommendation}
              </p>
              {ev.comments && <p className="text-xs text-slate-500">{ev.comments}</p>}
            </li>
          ))}
        </ul>
      )}

      <EvaluationModal
        open={evalOpen}
        onClose={() => setEvalOpen(false)}
        submitting={myEvaluation ? updateEvaluation.isPending : submitEvaluation.isPending}
        initialEvaluation={myEvaluation}
        onSubmit={(payload) => {
          const mutation = myEvaluation ? updateEvaluation : submitEvaluation;
          mutation.mutate(payload, {
            onSuccess: () => {
              toast('success', myEvaluation ? 'Evaluación actualizada' : 'Evaluación guardada');
              setEvalOpen(false);
            },
            onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo guardar la evaluación')),
          });
        }}
      />

      <ConfirmDialog
        open={confirmCancel}
        onClose={() => setConfirmCancel(false)}
        onConfirm={() =>
          cancel.mutate(interview.id, {
            onSuccess: () => {
              toast('success', 'Entrevista cancelada');
              setConfirmCancel(false);
            },
            onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo cancelar')),
          })
        }
        title="Cancelar entrevista"
        message="Se cancelará esta entrevista. Esta acción no se puede deshacer."
        confirmLabel="Cancelar entrevista"
        destructive
        loading={cancel.isPending}
      />
    </li>
  );
}

export function MyInterviewsPage() {
  const { data: interviews, isLoading, isError } = useMyInterviews();

  return (
    <div>
      <PageHeader title="Mis Entrevistas" description="Entrevistas asignadas y su evaluación" />

      {isLoading && (
        <div className="space-y-3">
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-24 w-full" />
        </div>
      )}
      {isError && (
        <EmptyState title="No se pudieron cargar las entrevistas" description="Intenta de nuevo en unos momentos." />
      )}
      {interviews && interviews.length === 0 && (
        <EmptyState title="Sin entrevistas asignadas" description="Aquí aparecerán las entrevistas que te agenden." />
      )}
      {interviews && interviews.length > 0 && (
        <ul className="space-y-3">
          {interviews.map((interview) => (
            <InterviewRow key={interview.id} interview={interview} />
          ))}
        </ul>
      )}
    </div>
  );
}
