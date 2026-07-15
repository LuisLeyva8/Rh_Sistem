import { useState } from 'react';
import { apiErrorMessage } from '../../../api/client';
import type { ManualGradeItem, PendingReviewResultRead } from '../../../api/types';
import { Badge } from '../../../shared/components/Badge';
import { Button } from '../../../shared/components/Button';
import { TextAreaField, TextField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';
import { useToast } from '../../../shared/components/Toast';
import { useSubmitManualGrade } from '../hooks/useExamReview';

type ExamOption = { value: string; label: string };
type ExamQuestionSnapshot = {
  id: number;
  kind: 'multiple_choice' | 'open';
  text: string;
  points: number;
  options?: ExamOption[] | null;
  correct_value?: string | null;
  expected_answer?: string | null;
  grading_mode?: 'ai' | 'human';
};
type ExamGradingDetailItem = {
  question_id: number;
  kind: 'multiple_choice' | 'open';
  earned_points: number;
  max_points: number;
  correct?: boolean;
  feedback?: string;
};

export function ManualGradingModal({
  result,
  onClose,
}: {
  result: PendingReviewResultRead | null;
  onClose: () => void;
}) {
  const { toast } = useToast();
  const submitGrade = useSubmitManualGrade();
  const questions = (result?.questions_snapshot ?? []) as unknown as ExamQuestionSnapshot[];
  const answers = (result?.answers ?? {}) as Record<string, string>;
  const detailByQuestion = new Map(
    ((result?.grading_detail ?? []) as unknown as ExamGradingDetailItem[]).map((item) => [item.question_id, item]),
  );
  const pendingQuestions = questions.filter((q) => q.kind === 'open' && q.grading_mode === 'human');

  const [grades, setGrades] = useState<Record<number, { score: string; feedback: string }>>({});

  function setGrade(questionId: number, field: 'score' | 'feedback', value: string) {
    setGrades((prev) => ({ ...prev, [questionId]: { score: prev[questionId]?.score ?? '', feedback: prev[questionId]?.feedback ?? '', [field]: value } }));
  }

  function handleSubmit() {
    if (!result) return;
    const items: ManualGradeItem[] = pendingQuestions.map((q) => ({
      question_id: q.id,
      score: Number(grades[q.id]?.score ?? 0),
      feedback: grades[q.id]?.feedback || null,
    }));
    if (items.some((item) => Number.isNaN(item.score))) {
      toast('error', 'Ingresa un puntaje numérico para cada pregunta pendiente');
      return;
    }
    submitGrade.mutate(
      { resultId: result.id, payload: { grades: items } },
      {
        onSuccess: () => {
          toast('success', 'Calificación registrada');
          setGrades({});
          onClose();
        },
        onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo registrar la calificación')),
      },
    );
  }

  return (
    <Modal
      open={Boolean(result)}
      onClose={onClose}
      title={`Calificar · ${result?.exam_title ?? ''}`}
      maxWidthClassName="max-w-2xl"
    >
      <div className="max-h-[65vh] space-y-3 overflow-y-auto pr-1">
        {questions.map((question) => {
          const detail = detailByQuestion.get(question.id);
          const candidateAnswer = answers[String(question.id)];
          const needsHumanGrade = question.kind === 'open' && question.grading_mode === 'human';

          return (
            <div key={question.id} className="rounded-[var(--rc-radius)] border border-slate-200 p-3">
              <div className="mb-2 flex items-start justify-between gap-2">
                <p className="text-sm font-medium text-slate-800">{question.text}</p>
                {!needsHumanGrade && (
                  <Badge tone={detail ? (detail.earned_points >= detail.max_points ? 'green' : 'amber') : 'slate'}>
                    {detail ? `${detail.earned_points}/${detail.max_points} pts` : `${question.points} pts`}
                  </Badge>
                )}
                {needsHumanGrade && <Badge tone="indigo">Pendiente · {question.points} pts máx.</Badge>}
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
                          isCorrect ? 'bg-emerald-50 text-emerald-800' : isChosen ? 'bg-red-50 text-red-800' : 'text-slate-600'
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
                <div className="space-y-2 text-xs">
                  <p className="text-slate-700">
                    <span className="font-medium">Respuesta: </span>
                    {candidateAnswer || '—'}
                  </p>
                  {!needsHumanGrade && detail?.feedback && (
                    <p className="text-slate-500">
                      <span className="font-medium">Feedback IA: </span>
                      {detail.feedback}
                    </p>
                  )}
                  {needsHumanGrade && (
                    <div className="grid gap-2 sm:grid-cols-[120px_1fr]">
                      <TextField
                        label="Puntos"
                        type="number"
                        min={0}
                        max={question.points}
                        step={0.01}
                        value={grades[question.id]?.score ?? ''}
                        onChange={(event) => setGrade(question.id, 'score', event.target.value)}
                      />
                      <TextAreaField
                        label="Feedback (opcional)"
                        rows={2}
                        value={grades[question.id]?.feedback ?? ''}
                        onChange={(event) => setGrade(question.id, 'feedback', event.target.value)}
                      />
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
        {questions.length === 0 && <p className="text-sm text-slate-500">Sin detalle disponible.</p>}
      </div>
      {result && (
        <div className="flex justify-end gap-2 border-t border-slate-200 pt-3">
          <Button variant="secondary" onClick={onClose}>
            Cancelar
          </Button>
          <Button loading={submitGrade.isPending} onClick={handleSubmit}>
            Enviar calificación
          </Button>
        </div>
      )}
    </Modal>
  );
}
