import { Plus, Trash2 } from 'lucide-react';
import { useState } from 'react';
import type { EvaluationCreate, Recommendation } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { SelectField, TextAreaField, TextField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';

const RECOMMENDATION_LABELS: Record<Recommendation, string> = {
  strong_yes: 'Definitivamente sí',
  yes: 'Sí',
  neutral: 'Neutral',
  no: 'No',
  strong_no: 'Definitivamente no',
};

interface ScoreRow {
  category: string;
  score: string;
}

interface EvaluationModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (payload: EvaluationCreate) => void;
  submitting: boolean;
}

export function EvaluationModal({ open, onClose, onSubmit, submitting }: EvaluationModalProps) {
  const [rows, setRows] = useState<ScoreRow[]>([{ category: '', score: '' }]);
  const [recommendation, setRecommendation] = useState<Recommendation | ''>('');
  const [strengths, setStrengths] = useState('');
  const [weaknesses, setWeaknesses] = useState('');
  const [comments, setComments] = useState('');

  const reset = () => {
    setRows([{ category: '', score: '' }]);
    setRecommendation('');
    setStrengths('');
    setWeaknesses('');
    setComments('');
  };

  const close = () => {
    reset();
    onClose();
  };

  const setRow = (index: number, patch: Partial<ScoreRow>) =>
    setRows((current) => current.map((row, i) => (i === index ? { ...row, ...patch } : row)));

  const canSubmit = Boolean(recommendation) && rows.some((row) => row.category.trim() && row.score.trim());

  const submit = () => {
    if (!recommendation) return;
    const scores: Record<string, number> = {};
    rows.forEach((row) => {
      const value = Number(row.score);
      if (row.category.trim() && !Number.isNaN(value)) scores[row.category.trim()] = value;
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
    <Modal open={open} onClose={close} title="Evaluar entrevista">
      <div className="space-y-4">
        <div className="space-y-2">
          <p className="text-sm font-medium text-slate-700">Puntajes por criterio</p>
          {rows.map((row, index) => (
            <div key={index} className="flex items-end gap-2">
              <div className="flex-1">
                <TextField
                  label="Criterio"
                  placeholder="Ej. Comunicación"
                  value={row.category}
                  onChange={(event) => setRow(index, { category: event.target.value })}
                />
              </div>
              <div className="w-28">
                <TextField
                  label="Puntaje (0-10)"
                  type="number"
                  step="0.01"
                  min={0}
                  max={10}
                  inputMode="decimal"
                  value={row.score}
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
          ))}
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => setRows((current) => [...current, { category: '', score: '' }])}
          >
            <Plus className="h-4 w-4" aria-hidden />
            Agregar criterio
          </Button>
        </div>

        <SelectField
          label="Recomendación"
          required
          placeholder="Selecciona…"
          options={Object.entries(RECOMMENDATION_LABELS).map(([value, label]) => ({ value, label }))}
          value={recommendation}
          onChange={(event) => setRecommendation(event.target.value as Recommendation)}
        />
        <TextAreaField label="Fortalezas" rows={2} value={strengths} onChange={(event) => setStrengths(event.target.value)} />
        <TextAreaField
          label="Áreas de oportunidad"
          rows={2}
          value={weaknesses}
          onChange={(event) => setWeaknesses(event.target.value)}
        />
        <TextAreaField label="Comentarios" rows={2} value={comments} onChange={(event) => setComments(event.target.value)} />

        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <Button type="button" variant="secondary" onClick={close}>
            Cancelar
          </Button>
          <Button type="button" disabled={!canSubmit} loading={submitting} onClick={submit}>
            Guardar evaluación
          </Button>
        </div>
      </div>
    </Modal>
  );
}
