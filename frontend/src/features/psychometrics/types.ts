/**
 * El backend valida `questions` con un schema estricto (`extra="forbid"`):
 * cada pregunta requiere `id`, `text` y `options` con `{ value, label, score }`.
 * Ver `backend/app/modules/psychometrics/scoring.py::TestQuestion`.
 */
export interface PsychometricOption {
  value: string;
  label: string;
  score: number;
}

export interface PsychometricQuestion {
  id: number;
  text: string;
  options: PsychometricOption[];
}

export function toQuestions(raw: Record<string, unknown>[]): PsychometricQuestion[] {
  return raw.map((item, index) => ({
    id: typeof item.id === 'number' ? item.id : index + 1,
    text: typeof item.text === 'string' ? item.text : '',
    options: Array.isArray(item.options)
      ? item.options.map((option, optionIndex) => {
          if (typeof option === 'string') {
            return { value: `opt_${index + 1}_${optionIndex + 1}`, label: option, score: 0 };
          }
          const o = option as Record<string, unknown>;
          return {
            value: typeof o.value === 'string' ? o.value : `opt_${index + 1}_${optionIndex + 1}`,
            label: typeof o.label === 'string' ? o.label : '',
            score: typeof o.score === 'number' ? o.score : 0,
          };
        })
      : [],
  }));
}
