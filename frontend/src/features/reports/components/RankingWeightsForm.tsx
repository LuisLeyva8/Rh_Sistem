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

  return (
    <section className="rounded-lg border border-slate-200 bg-white p-5">
      <h3 className="mb-3 text-sm font-semibold text-slate-700">Pesos del ranking</h3>
      <p className="mb-3 text-xs text-slate-500">
        No es necesario que sumen 100: el total se renormaliza sobre los componentes que cada candidato ya tiene evaluados.
      </p>
      <div className="grid gap-4 sm:grid-cols-4">
        {FIELDS.map(({ key, label }) => (
          <TextField
            key={key}
            label={label}
            type="number"
            min={0}
            step={1}
            inputMode="numeric"
            value={values[key]}
            onChange={(event) => setValues((current) => ({ ...current, [key]: event.target.value }))}
          />
        ))}
      </div>
      <div className="mt-4 flex justify-end">
        <Button
          size="sm"
          loading={update.isPending}
          onClick={() =>
            update.mutate(
              {
                ai_match: Number(values.ai_match) || 0,
                psychometric: Number(values.psychometric) || 0,
                technical_exam: Number(values.technical_exam) || 0,
                interview: Number(values.interview) || 0,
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
