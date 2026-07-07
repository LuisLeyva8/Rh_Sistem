import { Plus, Trash2 } from 'lucide-react';
import { emptyRow, type KeyValueRow, type KeyValueType } from '../utils/keyValueJson';
import { Button } from './Button';
import { CONTROL_CLASSES } from './FormField';

const TYPE_OPTIONS: { value: KeyValueType; label: string }[] = [
  { value: 'string', label: 'Texto' },
  { value: 'number', label: 'Número' },
  { value: 'boolean', label: 'Sí/No' },
  { value: 'json', label: 'JSON' },
];

interface KeyValueEditorProps {
  label: string;
  rows: KeyValueRow[];
  onChange: (rows: KeyValueRow[]) => void;
  error?: string;
}

/**
 * Editor de un objeto plano (`Record<string, unknown>`) como filas clave-valor
 * tipadas, para reemplazar el textarea de JSON crudo en formularios donde el
 * backend no expone un schema fijo (`tenant.settings`, `plan.limits`).
 */
export function KeyValueEditor({ label, rows, onChange, error }: KeyValueEditorProps) {
  const update = (id: string, patch: Partial<KeyValueRow>) =>
    onChange(rows.map((row) => (row.id === id ? { ...row, ...patch } : row)));

  const remove = (id: string) => onChange(rows.filter((row) => row.id !== id));

  return (
    <div>
      <div className="mb-1 flex items-center justify-between">
        <span className="text-sm font-medium text-slate-700">{label}</span>
        <Button type="button" size="sm" variant="ghost" onClick={() => onChange([...rows, emptyRow()])}>
          <Plus className="h-4 w-4" aria-hidden />
          Agregar
        </Button>
      </div>

      {rows.length === 0 ? (
        <p className="text-xs text-slate-400">Sin valores configurados.</p>
      ) : (
        <div className="space-y-2">
          {rows.map((row) => (
            <div key={row.id} className="flex flex-col gap-2 sm:flex-row sm:items-start">
              <div className="min-w-0 sm:w-1/3">
                <input
                  aria-label="Clave"
                  placeholder="clave"
                  className={CONTROL_CLASSES}
                  value={row.key}
                  onChange={(event) => update(row.id, { key: event.target.value })}
                />
              </div>
              <div className="w-full sm:w-28 sm:shrink-0">
                <select
                  aria-label="Tipo"
                  className={CONTROL_CLASSES}
                  value={row.type}
                  onChange={(event) => update(row.id, { type: event.target.value as KeyValueType })}
                >
                  {TYPE_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              </div>
              {row.type === 'boolean' ? (
                <label className="flex h-[38px] flex-1 items-center gap-2 text-sm text-slate-700">
                  <input
                    type="checkbox"
                    checked={row.checked}
                    onChange={(event) => update(row.id, { checked: event.target.checked })}
                  />
                  {row.checked ? 'Sí' : 'No'}
                </label>
              ) : (
                <div className="flex-1">
                  <input
                    aria-label="Valor"
                    placeholder={row.type === 'json' ? '{"a":1}' : 'valor'}
                    className={CONTROL_CLASSES}
                    value={row.text}
                    onChange={(event) => update(row.id, { text: event.target.value })}
                  />
                </div>
              )}
              <Button type="button" size="sm" variant="ghost" onClick={() => remove(row.id)}>
                <Trash2 className="h-4 w-4 text-red-500" aria-hidden />
              </Button>
            </div>
          ))}
        </div>
      )}
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
    </div>
  );
}
