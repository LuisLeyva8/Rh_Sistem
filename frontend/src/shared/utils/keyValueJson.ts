/**
 * Puente entre un objeto plano (`Record<string, unknown>`, ej. `tenant.settings`
 * o `plan.limits` — sin schema fijo en el backend) y filas editables de
 * `KeyValueEditor`, para no exponer JSON crudo en esos formularios.
 */
export type KeyValueType = 'string' | 'number' | 'boolean' | 'json';

export interface KeyValueRow {
  id: string;
  key: string;
  type: KeyValueType;
  /** Texto crudo para string/number/json. */
  text: string;
  /** Valor para type='boolean'. */
  checked: boolean;
}

let counter = 0;
function nextId(): string {
  counter += 1;
  return `kv-${counter}`;
}

function inferType(value: unknown): KeyValueType {
  if (typeof value === 'boolean') return 'boolean';
  if (typeof value === 'number') return 'number';
  if (typeof value === 'string') return 'string';
  return 'json';
}

function toText(value: unknown, type: KeyValueType): string {
  if (type === 'json') return JSON.stringify(value, null, 2);
  if (type === 'boolean') return '';
  return String(value);
}

export function emptyRow(): KeyValueRow {
  return { id: nextId(), key: '', type: 'string', text: '', checked: false };
}

export function rowsFromObject(obj: Record<string, unknown> | null | undefined): KeyValueRow[] {
  return Object.entries(obj ?? {}).map(([key, rawValue]) => {
    const type = inferType(rawValue);
    return {
      id: nextId(),
      key,
      type,
      text: toText(rawValue, type),
      checked: type === 'boolean' ? Boolean(rawValue) : false,
    };
  });
}

export interface KeyValueParseResult {
  value: Record<string, unknown>;
  error: string;
}

/** Filas con clave vacía se ignoran (fila "Agregar" recién creada sin llenar). */
export function objectFromRows(rows: KeyValueRow[]): KeyValueParseResult {
  const value: Record<string, unknown> = {};
  const seen = new Set<string>();

  for (const row of rows) {
    const key = row.key.trim();
    if (!key) continue;
    if (seen.has(key)) return { value: {}, error: `Clave duplicada: "${key}"` };
    seen.add(key);

    if (row.type === 'boolean') {
      value[key] = row.checked;
    } else if (row.type === 'number') {
      const num = Number(row.text);
      if (row.text.trim() === '' || Number.isNaN(num)) {
        return { value: {}, error: `Valor numérico inválido en "${key}"` };
      }
      value[key] = num;
    } else if (row.type === 'json') {
      try {
        value[key] = row.text.trim() ? JSON.parse(row.text) : null;
      } catch {
        return { value: {}, error: `JSON inválido en "${key}"` };
      }
    } else {
      value[key] = row.text;
    }
  }

  return { value, error: '' };
}
