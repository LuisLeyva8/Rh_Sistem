import { useEffect, useState } from 'react';
import { apiErrorMessage } from '../../../api/client';
import type { RankingWeights } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { TextField } from '../../../shared/components/FormField';
import { useToast } from '../../../shared/components/Toast';
import { useRankingWeights, useUpdateRankingWeights } from '../hooks/useRanking';

const FIELDS: { key: keyof RankingWeights; label: string }[] = [
  { key: 'ai_match', label: 'Match IA' },
  { key: 'psychometric', label: 'Psicométrico' },
  { key: 'technical_exam', label: 'Examen técnico' },
  { key: 'interview', label: 'Entrevista' },
];

const MIN_WEIGHT = 0;
const MAX_WEIGHT = 100;

function weightError(raw: string): string | undefined {
  const n = Number(raw);
  if (raw.trim() === '' || !Number.isFinite(n)) return 'Debe ser un número';
  if (n < MIN_WEIGHT || n > MAX_WEIGHT) return `Debe estar entre ${MIN_WEIGHT} y ${MAX_WEIGHT}`;
  return undefined;
}

export function RankingWeightsForm() {
  const { data: weights } = useRankingWeights();
  const update = useUpdateRankingWeights();
  const { toast } = useToast();
  const [values, setValues] = useState<Record<keyof RankingWeights, string>>({
    ai_match: '40',
    psychometric: '30',
    technical_exam: '20',
    interview: '10',
  });

  useEffect(() => {
    if (weights) {
      setValues({
        ai_match: String(weights.ai_match),
        psychometric: String(weights.psychometric),
        technical_exam: String(weights.technical_exam),
        interview: String(weights.interview),
      });
    }
  }, [weights]);

  const fieldErrors = FIELDS.map(({ key }) => weightError(values[key]));
  const hasFieldError = fieldErrors.some(Boolean);
  const allZero = FIELDS.every(({ key }) => Number(values[key]) === 0);
  const canSubmit = !hasFieldError && !allZero;

  return (
    <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
      <h3 className="mb-3 text-sm font-semibold text-slate-700">Pesos del ranking</h3>
      <p className="mb-3 text-xs text-slate-500">
        No es necesario que sumen 100: el total se renormaliza sobre los componentes que cada candidato ya tiene evaluados.
      </p>
      <div className="grid gap-4 sm:grid-cols-4">
        {FIELDS.map(({ key, label }, index) => (
          <TextField
            key={key}
            label={label}
            type="number"
            min={MIN_WEIGHT}
            max={MAX_WEIGHT}
            step={1}
            inputMode="numeric"
            value={values[key]}
            error={fieldErrors[index]}
            onChange={(event) => setValues((current) => ({ ...current, [key]: event.target.value }))}
          />
        ))}
      </div>
      {!hasFieldError && allZero && (
        <p className="mt-2 text-xs text-red-600">Al menos un peso debe ser mayor a 0.</p>
      )}
      <div className="mt-4 flex justify-end">
        <Button
          size="sm"
          disabled={!canSubmit}
          loading={update.isPending}
          onClick={() =>
            update.mutate(
              {
                ai_match: Number(values.ai_match),
                psychometric: Number(values.psychometric),
                technical_exam: Number(values.technical_exam),
                interview: Number(values.interview),
              },
              {
                onSuccess: () => toast('success', 'Pesos actualizados'),
                onError: (error) => toast('error', apiErrorMessage(error, 'No se pudieron guardar los pesos')),
              },
            )
          }
        >
          Guardar pesos
        </Button>
      </div>
    </section>
  );
}
