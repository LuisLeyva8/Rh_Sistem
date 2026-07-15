import { Badge } from '../../../shared/components/Badge';
import { TextAreaField } from '../../../shared/components/FormField';

const TEXT_KEYS = ['text', 'question', 'prompt', 'stem'];

type QuestionOption = { value: string; label: string };

function isQuestionOption(value: unknown): value is QuestionOption {
  return (
    typeof value === 'object' &&
    value !== null &&
    typeof (value as Record<string, unknown>).value === 'string' &&
    typeof (value as Record<string, unknown>).label === 'string'
  );
}

/**
 * Las preguntas llegan como `Dict[str, Any]` sin schema fijo en el tipo de
 * TS, pero tanto las psicométricas como las de examen técnico las sanea el
 * backend a `{id, text, options: [{value, label}]}`. Este renderer lee de
 * forma defensiva las claves más probables; si no reconoce nada, cae a
 * mostrar el JSON crudo y una respuesta de texto libre.
 */
export function QuestionRenderer({
  question,
  index,
  value,
  onChange,
}: {
  question: Record<string, unknown>;
  index: number;
  value: string;
  onChange: (value: string) => void;
}) {
  const text = TEXT_KEYS.map((key) => question[key]).find((v): v is string => typeof v === 'string');
  const category = typeof question.category === 'string' ? question.category : undefined;
  const options = Array.isArray(question.options)
    ? question.options.filter(isQuestionOption)
    : undefined;

  return (
    <div className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-4">
      <div className="mb-3 flex items-start justify-between gap-2">
        <p className="font-medium text-slate-800">
          {index + 1}. {text ?? <span className="font-mono text-xs">{JSON.stringify(question)}</span>}
        </p>
        {category && <Badge tone="indigo">{category}</Badge>}
      </div>

      {options && options.length > 0 ? (
        <div className="space-y-2">
          {options.map((option) => (
            <label key={option.value} className="flex items-center gap-2 text-sm text-slate-700">
              <input
                type="radio"
                name={`question-${index}`}
                checked={value === option.value}
                onChange={() => onChange(option.value)}
                className="h-4 w-4 accent-indigo-600"
              />
              {option.label}
            </label>
          ))}
        </div>
      ) : (
        <TextAreaField
          label="Tu respuesta"
          rows={4}
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
      )}
    </div>
  );
}
