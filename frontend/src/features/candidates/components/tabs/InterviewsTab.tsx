import { useState } from 'react';
import { apiErrorMessage } from '../../../../api/client';
import type { CandidateRead, InterviewCreate, InterviewKind } from '../../../../api/types';
import { Badge } from '../../../../shared/components/Badge';
import { Button } from '../../../../shared/components/Button';
import { SelectField, TextAreaField, TextField } from '../../../../shared/components/FormField';
import { Skeleton } from '../../../../shared/components/Skeleton';
import { useToast } from '../../../../shared/components/Toast';
import { formatDateTime } from '../../../../shared/utils/labels';
import { maxLengthError } from '../../../../shared/utils/validation';
import { useInterviewers } from '../../hooks/useCandidates';
import { useCandidateInterviews, useScheduleInterview } from '../../hooks/useCandidateInterviews';
import { INTERVIEW_KIND_LABELS, INTERVIEW_STATUS_LABELS, INTERVIEW_STATUS_TONES, toOptions } from '../../types';

const MIN_DURATION = 15;
const MAX_DURATION = 480;
const MAX_LOCATION = 500;
const MAX_MEETING_URL = 2000;
const MAX_NOTES = 5000;

function durationError(raw: string): string | undefined {
  const n = Number(raw);
  if (!raw.trim() || !Number.isFinite(n)) return 'Obligatorio';
  if (n < MIN_DURATION || n > MAX_DURATION) return `Debe estar entre ${MIN_DURATION} y ${MAX_DURATION} minutos`;
  return undefined;
}

const EMPTY_FORM = {
  interviewer_id: '',
  kind: '' as InterviewKind | '',
  scheduled_at: '',
  duration_minutes: '60',
  location: '',
  meeting_url: '',
  notes: '',
};

export function InterviewsTab({ candidate }: { candidate: CandidateRead }) {
  const { data: interviews, isLoading } = useCandidateInterviews(candidate.id);
  const { data: interviewers } = useInterviewers();
  const schedule = useScheduleInterview(candidate.id);
  const { toast } = useToast();
  const [form, setForm] = useState(EMPTY_FORM);

  const set = <K extends keyof typeof EMPTY_FORM>(key: K, value: (typeof EMPTY_FORM)[K]) =>
    setForm((current) => ({ ...current, [key]: value }));

  const canSubmit =
    form.interviewer_id &&
    form.kind &&
    form.scheduled_at &&
    !durationError(form.duration_minutes) &&
    form.location.length <= MAX_LOCATION &&
    form.meeting_url.length <= MAX_MEETING_URL &&
    form.notes.length <= MAX_NOTES;

  const submit = () => {
    if (!canSubmit) return;
    const payload: InterviewCreate = {
      interviewer_id: form.interviewer_id,
      kind: form.kind as InterviewKind,
      scheduled_at: `${form.scheduled_at}:00`,
      duration_minutes: Number(form.duration_minutes),
      location: form.location.trim() || null,
      meeting_url: form.meeting_url.trim() || null,
      notes: form.notes.trim() || null,
    };
    schedule.mutate(payload, {
      onSuccess: () => {
        setForm(EMPTY_FORM);
        toast('success', 'Entrevista agendada');
      },
      onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo agendar la entrevista')),
    });
  };

  return (
    <div className="space-y-6">
      <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
        <h3 className="mb-3 text-sm font-semibold text-slate-700">Agendar entrevista</h3>
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField
            label="Entrevistador"
            required
            placeholder="Selecciona…"
            options={(interviewers ?? []).map((u) => ({ value: u.id, label: u.full_name }))}
            value={form.interviewer_id}
            onChange={(event) => set('interviewer_id', event.target.value)}
          />
          <SelectField
            label="Tipo"
            required
            placeholder="Selecciona…"
            options={toOptions(INTERVIEW_KIND_LABELS)}
            value={form.kind}
            onChange={(event) => set('kind', event.target.value as InterviewKind)}
          />
          <TextField
            label="Fecha y hora"
            type="datetime-local"
            required
            value={form.scheduled_at}
            onChange={(event) => set('scheduled_at', event.target.value)}
          />
          <TextField
            label="Duración (minutos)"
            type="number"
            min={MIN_DURATION}
            max={MAX_DURATION}
            step={1}
            value={form.duration_minutes}
            error={durationError(form.duration_minutes)}
            onChange={(event) => set('duration_minutes', event.target.value)}
          />
          <TextField
            label="Ubicación / enlace de reunión"
            maxLength={MAX_LOCATION}
            value={form.location}
            error={maxLengthError(form.location, MAX_LOCATION, 'Ubicación')}
            onChange={(event) => set('location', event.target.value)}
          />
          <TextField
            label="URL de videollamada"
            maxLength={MAX_MEETING_URL}
            value={form.meeting_url}
            error={maxLengthError(form.meeting_url, MAX_MEETING_URL, 'URL')}
            onChange={(event) => set('meeting_url', event.target.value)}
          />
        </div>
        <div className="mt-4">
          <TextAreaField
            label="Notas"
            rows={2}
            maxLength={MAX_NOTES}
            value={form.notes}
            error={maxLengthError(form.notes, MAX_NOTES, 'Notas')}
            onChange={(event) => set('notes', event.target.value)}
          />
        </div>
        <div className="mt-4 flex justify-end">
          <Button disabled={!canSubmit} loading={schedule.isPending} onClick={submit}>
            Agendar
          </Button>
        </div>
      </section>

      <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
        <h3 className="mb-3 text-sm font-semibold text-slate-700">Entrevistas</h3>
        {isLoading && <Skeleton className="h-16 w-full" />}
        {interviews && interviews.length === 0 && <p className="text-sm text-slate-500">Sin entrevistas agendadas.</p>}
        {interviews && interviews.length > 0 && (
          <ul className="space-y-2">
            {interviews.map((interview) => (
              <li
                key={interview.id}
                className="flex items-center justify-between rounded-[var(--rc-radius)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow-sm)] p-3 text-sm"
              >
                <div>
                  <p className="font-medium text-slate-800">
                    {INTERVIEW_KIND_LABELS[interview.kind]} · {formatDateTime(interview.scheduled_at)}
                  </p>
                  <p className="text-xs text-slate-500">
                    {interview.duration_minutes} min
                    {interview.location ? ` · ${interview.location}` : ''}
                    {interview.meeting_url ? ` · ${interview.meeting_url}` : ''}
                  </p>
                </div>
                <Badge tone={INTERVIEW_STATUS_TONES[interview.status]}>
                  {INTERVIEW_STATUS_LABELS[interview.status]}
                </Badge>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
