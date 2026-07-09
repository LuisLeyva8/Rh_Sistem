import { Plus, Trash2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import type { EvaluationCreate, EvaluationRead, Recommendation } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { SelectField, TextAreaField, TextField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';
import { RECOMMENDATION_LABELS } from '../../../shared/utils/labels';
import { maxLengthError } from '../../../shared/utils/validation';

const MIN_SCORE = 1;
const MAX_SCORE = 5;
const MAX_CATEGORY = 100;
const MAX_ROWS = 20;
const MAX_TEXT = 5000;

interface ScoreRow {
  category: string;
  score: string;
}

function scoreError(raw: string): string | undefined {
  if (!raw.trim()) return 'Obligatorio';
  const n = Number(raw);
  if (!Number.isInteger(n)) return `Debe ser un entero (${MIN_SCORE}-${MAX_SCORE})`;
  if (n < MIN_SCORE || n > MAX_SCORE) return `Debe estar entre ${MIN_SCORE} y ${MAX_SCORE}`;
  return undefined;
}

function rowsFromEvaluation(evaluation: EvaluationRead | null | undefined): ScoreRow[] {
  if (!evaluation || Object.keys(evaluation.scores).length === 0) return [{ category: '', score: '' }];
  return Object.entries(evaluation.scores).map(([category, score]) => ({
    category,
    score: String(score),
  }));
}

interface EvaluationModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (payload: EvaluationCreate) => void;
  submitting: boolean;
  /** Evaluación ya existente del propio evaluador: precarga el formulario en modo edición. */
  initialEvaluation?: EvaluationRead | null;
}

export function EvaluationModal({
  open,
  onClose,
  onSubmit,
  submitting,
  initialEvaluation,
}: EvaluationModalProps) {
  const [rows, setRows] = useState<ScoreRow[]>(() => rowsFromEvaluation(initialEvaluation));
  const [recommendation, setRecommendation] = useState<Recommendation | ''>(
    initialEvaluation?.recommendation ?? '',
  );
  const [strengths, setStrengths] = useState(initialEvaluation?.strengths ?? '');
  const [weaknesses, setWeaknesses] = useState(initialEvaluation?.weaknesses ?? '');
  const [comments, setComments] = useState(initialEvaluation?.comments ?? '');

  const isEditing = Boolean(initialEvaluation);

  const reset = () => {
    setRows(rowsFromEvaluation(initialEvaluation));
    setRecommendation(initialEvaluation?.recommendation ?? '');
    setStrengths(initialEvaluation?.strengths ?? '');
    setWeaknesses(initialEvaluation?.weaknesses ?? '');
    setComments(initialEvaluation?.comments ?? '');
  };

  // Reabrir el modal (misma entrevista u otra) siempre debe reflejar la
  // evaluación vigente, no lo que haya quedado de una apertura anterior.
  useEffect(() => {
    if (open) reset();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, initialEvaluation]);

  const close = () => {
    reset();
    onClose();
  };

  const setRow = (index: number, patch: Partial<ScoreRow>) =>
    setRows((current) => current.map((row, i) => (i === index ? { ...row, ...patch } : row)));

  const trimmedCategories = rows.map((row) => row.category.trim());
  const duplicateCategories = new Set(
    trimmedCategories.filter((name, index) => name && trimmedCategories.indexOf(name) !== index),
  );

  const rowErrors = rows.map((row, index) => ({
    category:
      !row.category.trim()
        ? undefined
        : maxLengthError(row.category, MAX_CATEGORY, 'Criterio') ??
          (duplicateCategories.has(trimmedCategories[index]!) ? 'Criterio repetido' : undefined),
    score: scoreError(row.score),
  }));

  const allRowsFilled = rows.every((row) => row.category.trim() && row.score.trim());
  const noRowErrors = rowErrors.every((e) => !e.category && !e.score);
  const canSubmit =
    Boolean(recommendation) &&
    allRowsFilled &&
    noRowErrors &&
    duplicateCategories.size === 0 &&
    strengths.length <= MAX_TEXT &&
    weaknesses.length <= MAX_TEXT &&
    comments.length <= MAX_TEXT;

  const submit = () => {
    if (!canSubmit || !recommendation) return;
    const scores: Record<string, number> = {};
    rows.forEach((row) => {
      scores[row.category.trim()] = Number(row.score);
    });
    onSubmit({
      scores,
      recommendation,
      strengths: strengths.trim() || null,
      weaknesses: weaknesses.trim() || null,
      comments: comments.trim() || null,
    });
    reset();
  };

  return (
    <Modal
      open={open}
      onClose={close}
      title={isEditing ? 'Ver / editar evaluación' : 'Evaluar entrevista'}
      maxWidthClassName="max-w-xl"
    >
      <div className="space-y-4">
        <div className="space-y-2">
          <p className="text-sm font-medium text-slate-700">Puntajes por criterio</p>
          {rows.map((row, index) => (
            <div key={index} className="flex flex-col gap-2 sm:flex-row sm:items-end">
              <div className="flex-1">
                <TextField
                  label="Criterio"
                  placeholder="Ej. Comunicación"
                  maxLength={MAX_CATEGORY}
                  value={row.category}
                  error={rowErrors[index]!.category}
                  onChange={(event) => setRow(index, { category: event.target.value })}
                />
              </div>
              <div className="flex items-end gap-2">
                <div className="w-24 flex-1 sm:w-28 sm:flex-none">
                  <TextField
                    label={`Puntaje (${MIN_SCORE}-${MAX_SCORE})`}
                    type="number"
                    step={1}
                    min={MIN_SCORE}
                    max={MAX_SCORE}
                    inputMode="numeric"
                    value={row.score}
                    error={rowErrors[index]!.score}
                    onChange={(event) => setRow(index, { score: event.target.value })}
                  />
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={rows.length <= 1}
                  onClick={() => setRows((current) => current.filter((_, i) => i !== index))}
                >
                  <Trash2 className="h-4 w-4 text-red-500" aria-hidden />
                </Button>
              </div>
            </div>
          ))}
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={rows.length >= MAX_ROWS}
            onClick={() => setRows((current) => [...current, { category: '', score: '' }])}
          >
            <Plus className="h-4 w-4" aria-hidden />
            Agregar criterio
          </Button>
          {rows.length >= MAX_ROWS && (
            <p className="text-xs text-slate-500">Máximo {MAX_ROWS} criterios por evaluación.</p>
          )}
        </div>

        <SelectField
          label="Recomendación"
          required
          placeholder="Selecciona…"
          options={Object.entries(RECOMMENDATION_LABELS).map(([value, label]) => ({ value, label }))}
          value={recommendation}
          onChange={(event) => setRecommendation(event.target.value as Recommendation)}
        />
        <TextAreaField
          label="Fortalezas"
          rows={2}
          maxLength={MAX_TEXT}
          value={strengths}
          error={maxLengthError(strengths, MAX_TEXT, 'Fortalezas')}
          onChange={(event) => setStrengths(event.target.value)}
        />
        <TextAreaField
          label="Áreas de oportunidad"
          rows={2}
          maxLength={MAX_TEXT}
          value={weaknesses}
          error={maxLengthError(weaknesses, MAX_TEXT, 'Áreas de oportunidad')}
          onChange={(event) => setWeaknesses(event.target.value)}
        />
        <TextAreaField
          label="Comentarios"
          rows={2}
          maxLength={MAX_TEXT}
          value={comments}
          error={maxLengthError(comments, MAX_TEXT, 'Comentarios')}
          onChange={(event) => setComments(event.target.value)}
        />

        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <Button type="button" variant="secondary" onClick={close}>
            Cancelar
          </Button>
          <Button type="button" disabled={!canSubmit} loading={submitting} onClick={submit}>
            {isEditing ? 'Guardar cambios' : 'Guardar evaluación'}
          </Button>
        </div>
      </div>
    </Modal>
  );
}
