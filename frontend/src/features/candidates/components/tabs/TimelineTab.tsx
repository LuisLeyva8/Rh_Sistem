import { useState } from 'react';
import { apiErrorMessage } from '../../../../api/client';
import type { CandidateRead, CandidateState, StepRead } from '../../../../api/types';
import type { BadgeTone } from '../../../../shared/components/Badge';
import { Badge } from '../../../../shared/components/Badge';
import { Button } from '../../../../shared/components/Button';
import { SelectField, TextAreaField } from '../../../../shared/components/FormField';
import { Skeleton } from '../../../../shared/components/Skeleton';
import { useToast } from '../../../../shared/components/Toast';
import {
  BLOCK_TYPE_LABELS,
  CANDIDATE_STATE_LABELS,
  RECOMMENDATION_LABELS,
  STATE_TRIGGER_LABELS,
  WORKFLOW_STEP_STATUS_LABELS,
  formatDateTime,
} from '../../../../shared/utils/labels';
import {
  useAddCandidateNote,
  useCandidateHistory,
  useCandidateInterviewEvaluations,
  useCandidateNotes,
  useTransitionCandidate,
} from '../../hooks/useCandidates';
import {
  useAdvanceCandidateWorkflow,
  useCandidateWorkflow,
  useSkipCandidateWorkflowStep,
} from '../../hooks/useCandidateWorkflow';
import { INTERVIEW_KIND_LABELS, toOptions } from '../../types';

const STEP_STATUS_TONES: Record<StepRead['status'], BadgeTone> = {
  pending: 'slate',
  active: 'sky',
  completed: 'green',
  skipped: 'amber',
};

function WorkflowSection({ candidate }: { candidate: CandidateRead }) {
  const { data: instance, isLoading, isError } = useCandidateWorkflow(candidate.id);
  const advance = useAdvanceCandidateWorkflow(candidate.id);
  const skip = useSkipCandidateWorkflowStep(candidate.id);
  const { toast } = useToast();
  const [comment, setComment] = useState('');

  if (isLoading) return <Skeleton className="h-40 w-full" />;
  if (isError || !instance) {
    return <p className="text-sm text-slate-500">Este candidato no tiene un workflow asignado.</p>;
  }

  const activeStep = instance.steps.find((step) => step.status === 'active');
  const busy = advance.isPending || skip.isPending;

  const runAction = (mutate: typeof advance.mutate) => {
    mutate(
      { comment: comment.trim() || null },
      {
        onSuccess: () => {
          setComment('');
          toast('success', 'Workflow actualizado');
        },
        onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo actualizar el workflow')),
      },
    );
  };

  return (
    <div className="space-y-3">
      <ol className="space-y-2">
        {instance.steps.map((step: StepRead) => (
          <li
            key={step.id}
            className={`flex items-center justify-between rounded-md border px-3 py-2 text-sm ${
              step.status === 'active' ? 'border-sky-300 bg-sky-50' : '[border:var(--rc-surface-border)] [background:var(--rc-surface-bg)]'
            }`}
          >
            <div>
              <p className="font-medium text-slate-800">
                {step.position + 1}. {step.name}
              </p>
              <p className="text-xs text-slate-500">{BLOCK_TYPE_LABELS[step.block_type]}</p>
            </div>
            <Badge tone={STEP_STATUS_TONES[step.status]}>{WORKFLOW_STEP_STATUS_LABELS[step.status]}</Badge>
          </li>
        ))}
      </ol>

      {activeStep && instance.status === 'active' && (
        <div className="space-y-2 rounded-md border border-slate-200 bg-slate-50 p-3">
          <TextAreaField
            label={`Comentario para "${activeStep.name}" (opcional)`}
            rows={2}
            value={comment}
            onChange={(event) => setComment(event.target.value)}
          />
          <div className="flex gap-2">
            <Button size="sm" onClick={() => runAction(advance.mutate)} loading={advance.isPending} disabled={busy}>
              Avanzar
            </Button>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => runAction(skip.mutate)}
              loading={skip.isPending}
              disabled={busy}
            >
              Omitir paso
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

function TransitionSection({ candidate }: { candidate: CandidateRead }) {
  const transition = useTransitionCandidate(candidate.id);
  const { toast } = useToast();
  const [toState, setToState] = useState<CandidateState | ''>('');
  const [comment, setComment] = useState('');

  return (
    <div className="grid gap-3 sm:grid-cols-[1fr_2fr_auto] sm:items-end">
      <SelectField
        label="Cambiar estado a"
        placeholder="Selecciona…"
        options={toOptions(CANDIDATE_STATE_LABELS)}
        value={toState}
        onChange={(event) => setToState(event.target.value as CandidateState)}
      />
      <TextAreaField
        label="Comentario (opcional)"
        rows={1}
        value={comment}
        onChange={(event) => setComment(event.target.value)}
      />
      <Button
        disabled={!toState}
        loading={transition.isPending}
        onClick={() =>
          transition.mutate(
            { to_state: toState as CandidateState, comment: comment.trim() || null },
            {
              onSuccess: () => {
                setToState('');
                setComment('');
                toast('success', 'Estado actualizado');
              },
              onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo cambiar el estado')),
            },
          )
        }
      >
        Aplicar
      </Button>
    </div>
  );
}

function HistorySection({ candidateId }: { candidateId: string }) {
  const { data: history, isLoading } = useCandidateHistory(candidateId);

  if (isLoading) return <Skeleton className="h-24 w-full" />;
  if (!history || history.length === 0) return <p className="text-sm text-slate-500">Sin historial aún.</p>;

  return (
    <ul className="space-y-2">
      {history.map((entry) => (
        <li key={entry.id} className="flex items-center justify-between border-b border-slate-100 pb-2 text-sm">
          <div>
            <p className="text-slate-700">
              {entry.from_state ? CANDIDATE_STATE_LABELS[entry.from_state] : 'Inicio'} →{' '}
              <span className="font-medium">{CANDIDATE_STATE_LABELS[entry.to_state]}</span>
            </p>
            {entry.comment && <p className="text-xs text-slate-500">{entry.comment}</p>}
          </div>
          <div className="text-right text-xs text-slate-400">
            <p>{STATE_TRIGGER_LABELS[entry.trigger]}</p>
            <p>{formatDateTime(entry.created_at)}</p>
          </div>
        </li>
      ))}
    </ul>
  );
}

const RECOMMENDATION_TONES: Record<string, BadgeTone> = {
  strong_yes: 'green',
  yes: 'green',
  neutral: 'slate',
  no: 'red',
  strong_no: 'red',
};

function InterviewEvaluationsSection({ candidateId }: { candidateId: string }) {
  const { data: evaluations, isLoading } = useCandidateInterviewEvaluations(candidateId);

  if (isLoading) return <Skeleton className="h-24 w-full" />;
  if (!evaluations || evaluations.length === 0) {
    return <p className="text-sm text-slate-500">Sin evaluaciones de entrevista aún.</p>;
  }

  return (
    <ul className="space-y-3">
      {evaluations.map((evaluation) => (
        <li key={evaluation.id} className="rounded-[var(--rc-radius)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow-sm)] p-3 text-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-medium text-slate-800">
              {INTERVIEW_KIND_LABELS[evaluation.interview_kind]} · {formatDateTime(evaluation.interview_scheduled_at)}
            </p>
            <div className="flex items-center gap-2">
              <span className="text-xs text-slate-500">Puntaje general: {evaluation.overall_score}</span>
              <Badge tone={RECOMMENDATION_TONES[evaluation.recommendation] ?? 'slate'}>
                {RECOMMENDATION_LABELS[evaluation.recommendation]}
              </Badge>
            </div>
          </div>
          <ul className="mt-2 flex flex-wrap gap-2">
            {Object.entries(evaluation.scores).map(([category, score]) => (
              <li key={category} className="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
                {category}: {score}/5
              </li>
            ))}
          </ul>
          {evaluation.strengths && (
            <p className="mt-2 text-xs text-slate-600">
              <span className="font-medium">Fortalezas: </span>
              {evaluation.strengths}
            </p>
          )}
          {evaluation.weaknesses && (
            <p className="mt-1 text-xs text-slate-600">
              <span className="font-medium">Áreas de oportunidad: </span>
              {evaluation.weaknesses}
            </p>
          )}
          {evaluation.comments && (
            <p className="mt-1 text-xs text-slate-600">
              <span className="font-medium">Comentarios: </span>
              {evaluation.comments}
            </p>
          )}
        </li>
      ))}
    </ul>
  );
}

function NotesSection({ candidateId }: { candidateId: string }) {
  const { data: notes, isLoading } = useCandidateNotes(candidateId);
  const addNote = useAddCandidateNote(candidateId);
  const { toast } = useToast();
  const [body, setBody] = useState('');

  return (
    <div className="space-y-3">
      <TextAreaField label="Nueva nota" rows={2} value={body} onChange={(event) => setBody(event.target.value)} />
      <Button
        size="sm"
        disabled={!body.trim()}
        loading={addNote.isPending}
        onClick={() =>
          addNote.mutate(
            { body: body.trim() },
            {
              onSuccess: () => {
                setBody('');
                toast('success', 'Nota agregada');
              },
              onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo agregar la nota')),
            },
          )
        }
      >
        Agregar nota
      </Button>

      {isLoading && <Skeleton className="h-16 w-full" />}
      {notes && notes.length === 0 && <p className="text-sm text-slate-500">Sin notas aún.</p>}
      {notes && notes.length > 0 && (
        <ul className="space-y-2">
          {notes.map((note) => (
            <li key={note.id} className="rounded-[var(--rc-radius)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow-sm)] p-3 text-sm">
              <p className="whitespace-pre-wrap text-slate-700">{note.body}</p>
              <p className="mt-1 text-xs text-slate-400">{formatDateTime(note.created_at)}</p>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function TimelineTab({ candidate }: { candidate: CandidateRead }) {
  return (
    <div className="space-y-6">
      <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
        <h3 className="mb-3 text-sm font-semibold text-slate-700">Flujo de trabajo</h3>
        <WorkflowSection candidate={candidate} />
      </section>
      <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
        <h3 className="mb-3 text-sm font-semibold text-slate-700">Cambio manual de estado</h3>
        <TransitionSection candidate={candidate} />
      </section>
      <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
        <h3 className="mb-3 text-sm font-semibold text-slate-700">Historial de estados</h3>
        <HistorySection candidateId={candidate.id} />
      </section>
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
          <h3 className="mb-3 text-sm font-semibold text-slate-700">Evaluaciones de entrevista</h3>
          <InterviewEvaluationsSection candidateId={candidate.id} />
        </section>
        <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
          <h3 className="mb-3 text-sm font-semibold text-slate-700">Notas internas</h3>
          <NotesSection candidateId={candidate.id} />
        </section>
      </div>
    </div>
  );
}
