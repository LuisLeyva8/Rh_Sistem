import { Eye, Upload } from 'lucide-react';
import { useRef, useState, type ChangeEvent } from 'react';
import { apiErrorMessage } from '../../../../api/client';
import type { ExamResultRead, ResultRead, CandidateRead } from '../../../../api/types';
import { Badge } from '../../../../shared/components/Badge';
import { Button } from '../../../../shared/components/Button';
import { SelectField } from '../../../../shared/components/FormField';
import { Modal } from '../../../../shared/components/Modal';
import { Skeleton } from '../../../../shared/components/Skeleton';
import { useToast } from '../../../../shared/components/Toast';
import { formatDateTime } from '../../../../shared/utils/labels';
import {
  useAssignPsychometricTest,
  useAssignTechnicalExam,
  useCancelExamAssignment,
  useCancelPsychometricAssignment,
  useCandidateExamResults,
  useCandidatePsychometrics,
  usePsychometricTests,
  useUploadExamScan,
  useVacancyExams,
} from '../../hooks/useCandidateEvaluations';
import { EXAM_RESULT_STATUS_LABELS, EXAM_RESULT_STATUS_TONES, RESULT_STATUS_LABELS, RESULT_STATUS_TONES } from '../../types';

type PsychometricOption = { value: string; label: string; score: number };
type PsychometricQuestionSnapshot = { id: number; text: string; options: PsychometricOption[] };

/** Junta `questions_snapshot` (preguntas + puntaje por opción) con `answers`
 * (opción elegida) para mostrar la revisión pregunta-por-pregunta. */
function PsychometricAnswersModal({ result, onClose }: { result: ResultRead | null; onClose: () => void }) {
  const questions = (result?.questions_snapshot ?? []) as unknown as PsychometricQuestionSnapshot[];
  const answers = (result?.answers ?? {}) as Record<string, string>;

  return (
    <Modal
      open={Boolean(result)}
      onClose={onClose}
      title={`Respuestas · ${result?.test_name ?? ''}`}
      maxWidthClassName="max-w-xl"
    >
      <div className="max-h-[65vh] space-y-3 overflow-y-auto pr-1">
        {questions.map((question) => {
          const chosen = question.options.find((option) => option.value === answers[String(question.id)]);
          const maxScore = Math.max(...question.options.map((option) => option.score));
          return (
            <div key={question.id} className="rounded-[var(--rc-radius)] border border-slate-200 p-3">
              <div className="mb-1 flex items-start justify-between gap-2">
                <p className="text-sm font-medium text-slate-800">{question.text}</p>
                <Badge tone={chosen ? (chosen.score >= maxScore ? 'green' : 'amber') : 'slate'}>
                  {chosen ? `${chosen.score}/${maxScore} pts` : 'Sin responder'}
                </Badge>
              </div>
              <p className="text-xs text-slate-600">{chosen?.label ?? '—'}</p>
            </div>
          );
        })}
        {questions.length === 0 && <p className="text-sm text-slate-500">Sin detalle disponible.</p>}
      </div>
    </Modal>
  );
}

type ExamOption = { value: string; label: string };
type ExamQuestionSnapshot = {
  id: number;
  kind: 'multiple_choice' | 'open';
  text: string;
  points: number;
  options?: ExamOption[] | null;
  correct_value?: string | null;
  expected_answer?: string | null;
};
type ExamGradingDetailItem = {
  question_id: number;
  kind: 'multiple_choice' | 'open';
  earned_points: number;
  max_points: number;
  correct?: boolean;
  feedback?: string;
};

/** Junta `questions_snapshot` (preguntas + opciones/guía), `answers`
 * (respuesta del candidato) y `grading_detail` (puntos/correctitud) para
 * mostrar la revisión pregunta-por-pregunta. */
function ExamAnswersModal({ result, onClose }: { result: ExamResultRead | null; onClose: () => void }) {
  const questions = (result?.questions_snapshot ?? []) as unknown as ExamQuestionSnapshot[];
  const answers = (result?.answers ?? {}) as Record<string, string>;
  const detailByQuestion = new Map(
    ((result?.grading_detail ?? []) as unknown as ExamGradingDetailItem[]).map((item) => [item.question_id, item]),
  );

  return (
    <Modal
      open={Boolean(result)}
      onClose={onClose}
      title={`Respuestas · ${result?.exam_title ?? ''}`}
      maxWidthClassName="max-w-2xl"
    >
      <div className="max-h-[65vh] space-y-3 overflow-y-auto pr-1">
        {questions.map((question) => {
          const detail = detailByQuestion.get(question.id);
          const candidateAnswer = answers[String(question.id)];
          return (
            <div key={question.id} className="rounded-[var(--rc-radius)] border border-slate-200 p-3">
              <div className="mb-2 flex items-start justify-between gap-2">
                <p className="text-sm font-medium text-slate-800">{question.text}</p>
                <Badge tone={detail ? (detail.earned_points >= detail.max_points ? 'green' : 'amber') : 'slate'}>
                  {detail ? `${detail.earned_points}/${detail.max_points} pts` : `${question.points} pts`}
                </Badge>
              </div>
              {question.kind === 'multiple_choice' ? (
                <ul className="space-y-1">
                  {(question.options ?? []).map((option) => {
                    const isChosen = option.value === candidateAnswer;
                    const isCorrect = option.value === question.correct_value;
                    return (
                      <li
                        key={option.value}
                        className={`rounded px-2 py-1 text-xs ${
                          isCorrect
                            ? 'bg-emerald-50 text-emerald-800'
                            : isChosen
                              ? 'bg-red-50 text-red-800'
                              : 'text-slate-600'
                        }`}
                      >
                        {isChosen ? '→ ' : ''}
                        {option.label}
                        {isCorrect ? ' (correcta)' : ''}
                      </li>
                    );
                  })}
                </ul>
              ) : (
                <div className="space-y-1 text-xs">
                  <p className="text-slate-700">
                    <span className="font-medium">Respuesta: </span>
                    {candidateAnswer || '—'}
                  </p>
                  {question.expected_answer && (
                    <p className="text-slate-500">
                      <span className="font-medium">Guía esperada: </span>
                      {question.expected_answer}
                    </p>
                  )}
                  {detail?.feedback && (
                    <p className="text-slate-500">
                      <span className="font-medium">Feedback IA: </span>
                      {detail.feedback}
                    </p>
                  )}
                </div>
              )}
            </div>
          );
        })}
        {questions.length === 0 && <p className="text-sm text-slate-500">Sin detalle disponible.</p>}
      </div>
    </Modal>
  );
}

function PsychometricSection({ candidate }: { candidate: CandidateRead }) {
  const { data: results, isLoading } = useCandidatePsychometrics(candidate.id);
  const { data: tests } = usePsychometricTests();
  const assign = useAssignPsychometricTest(candidate.id);
  const cancel = useCancelPsychometricAssignment(candidate.id);
  const { toast } = useToast();
  const [testId, setTestId] = useState('');
  const [answersResult, setAnswersResult] = useState<ResultRead | null>(null);

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end gap-2">
        <SelectField
          label="Asignar prueba psicométrica"
          placeholder="Selecciona…"
          options={(tests ?? []).map((t) => ({ value: t.id, label: t.name }))}
          value={testId}
          onChange={(event) => setTestId(event.target.value)}
        />
        <Button
          size="sm"
          disabled={!testId}
          loading={assign.isPending}
          onClick={() =>
            assign.mutate(
              { test_id: testId, expires_in_days: 7 },
              {
                onSuccess: () => {
                  setTestId('');
                  toast('success', 'Prueba asignada; enlace generado');
                },
                onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo asignar la prueba')),
              },
            )
          }
        >
          Asignar
        </Button>
      </div>

      {isLoading && <Skeleton className="h-16 w-full" />}
      {results && results.length === 0 && <p className="text-sm text-slate-500">Sin pruebas asignadas.</p>}
      {results && results.length > 0 && (
        <ul className="space-y-2">
          {results.map((result) => (
            <li
              key={result.id}
              className="flex items-center justify-between rounded-[var(--rc-radius)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow-sm)] p-3 text-sm"
            >
              <div>
                <p className="font-medium text-slate-800">{result.test_name}</p>
                <p className="text-xs text-slate-500">
                  {result.score != null ? `Puntaje: ${result.score}` : 'Sin calificar'} ·{' '}
                  {formatDateTime(result.completed_at ?? result.created_at)}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Badge tone={RESULT_STATUS_TONES[result.status]}>{RESULT_STATUS_LABELS[result.status]}</Badge>
                {result.status === 'completed' && (
                  <Button size="sm" variant="ghost" onClick={() => setAnswersResult(result)}>
                    <Eye className="h-4 w-4" aria-hidden />
                  </Button>
                )}
                {result.status === 'pending' && (
                  <Button size="sm" variant="ghost" loading={cancel.isPending} onClick={() => cancel.mutate(result.id)}>
                    Cancelar
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
      <PsychometricAnswersModal result={answersResult} onClose={() => setAnswersResult(null)} />
    </div>
  );
}

function TechnicalExamSection({ candidate }: { candidate: CandidateRead }) {
  const { data: results, isLoading } = useCandidateExamResults(candidate.id);
  const { data: exams } = useVacancyExams(candidate.vacancy_id);
  const assign = useAssignTechnicalExam(candidate.id);
  const cancel = useCancelExamAssignment(candidate.id);
  const uploadScan = useUploadExamScan(candidate.id);
  const { toast } = useToast();
  const [examId, setExamId] = useState('');
  const [gradingResult, setGradingResult] = useState<ExamResultRead | null>(null);
  const scanInputRef = useRef<HTMLInputElement>(null);
  const scanTargetRef = useRef<string | null>(null);

  const onScanFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    const resultId = scanTargetRef.current;
    if (!file || !resultId) return;
    uploadScan.mutate(
      { resultId, file },
      {
        onSuccess: () => toast('success', 'Escaneo subido; se procesará con IA'),
        onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo subir el escaneo')),
      },
    );
    event.target.value = '';
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end gap-2">
        <SelectField
          label="Asignar examen técnico"
          placeholder="Selecciona…"
          options={(exams ?? []).map((e) => ({ value: e.id, label: e.title }))}
          value={examId}
          onChange={(event) => setExamId(event.target.value)}
        />
        <Button
          size="sm"
          disabled={!examId}
          loading={assign.isPending}
          onClick={() =>
            assign.mutate(
              { exam_id: examId, expires_in_days: 7 },
              {
                onSuccess: () => {
                  setExamId('');
                  toast('success', 'Examen asignado; enlace generado');
                },
                onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo asignar el examen')),
              },
            )
          }
        >
          Asignar
        </Button>
      </div>

      {isLoading && <Skeleton className="h-16 w-full" />}
      {results && results.length === 0 && <p className="text-sm text-slate-500">Sin exámenes asignados.</p>}
      {results && results.length > 0 && (
        <ul className="space-y-2">
          {results.map((result) => (
            <li
              key={result.id}
              className="flex items-center justify-between rounded-[var(--rc-radius)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow-sm)] p-3 text-sm"
            >
              <div>
                <p className="font-medium text-slate-800">{result.exam_title}</p>
                <p className="text-xs text-slate-500">
                  {result.score != null ? `Puntaje: ${result.score}` : 'Sin calificar'} ·{' '}
                  {formatDateTime(result.graded_at ?? result.submitted_at ?? result.created_at)}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Badge tone={EXAM_RESULT_STATUS_TONES[result.status]}>
                  {EXAM_RESULT_STATUS_LABELS[result.status]}
                </Badge>
                {result.status === 'graded' && (
                  <Button size="sm" variant="ghost" onClick={() => setGradingResult(result)}>
                    <Eye className="h-4 w-4" aria-hidden />
                  </Button>
                )}
                {(result.status === 'pending' || result.status === 'submitted') && (
                  <Button
                    size="sm"
                    variant="ghost"
                    loading={uploadScan.isPending}
                    onClick={() => {
                      scanTargetRef.current = result.id;
                      scanInputRef.current?.click();
                    }}
                  >
                    <Upload className="h-4 w-4" aria-hidden />
                  </Button>
                )}
                {result.status === 'pending' && (
                  <Button size="sm" variant="ghost" loading={cancel.isPending} onClick={() => cancel.mutate(result.id)}>
                    Cancelar
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
      <input ref={scanInputRef} type="file" accept="image/*,.pdf" className="hidden" onChange={onScanFileChange} />
      <ExamAnswersModal result={gradingResult} onClose={() => setGradingResult(null)} />
    </div>
  );
}

export function EvaluationsTab({ candidate }: { candidate: CandidateRead }) {
  return (
    <div className="space-y-6">
      <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
        <h3 className="mb-3 text-sm font-semibold text-slate-700">Pruebas psicométricas</h3>
        <PsychometricSection candidate={candidate} />
      </section>
      <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
        <h3 className="mb-3 text-sm font-semibold text-slate-700">Exámenes técnicos</h3>
        <TechnicalExamSection candidate={candidate} />
      </section>
    </div>
  );
}
