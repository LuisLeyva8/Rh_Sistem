import metadata from 'libphonenumber-js/metadata.min.json';
import { CONTROL_CLASSES, ERROR_CLASSES } from './FormField';

// CONTROL_CLASSES trae `w-full`: no sirve para las dos mitades del campo
// compuesto (el ganador entre `w-full` y `w-36` depende del orden del
// stylesheet generado por Tailwind, no del string, así que el select podía
// terminar estirado a todo el ancho). Se quita aquí y el ancho lo da flex.
const BASE_CLASSES = CONTROL_CLASSES.replace(/\bw-full\b/, '').trim();

const REGION_NAMES = new Intl.DisplayNames(['es'], { type: 'region' });

// `country_calling_codes` mapea código -> lista de países que lo comparten
// (ej. "1" -> ["US", "AG", "AI", ...]); el primero es el país "principal"
// que ya cura la librería, así evitamos hardcodear ni el código ni el nombre.
const COUNTRY_CODES = Object.entries(
  metadata.country_calling_codes as Record<string, string[]>,
)
  .map(([callingCode, countries]) => {
    const country = countries[0]!;
    const name = REGION_NAMES.of(country) ?? country;
    return { value: `+${callingCode}`, label: `+${callingCode} ${name}` };
  })
  .sort((a, b) => a.label.localeCompare(b.label, 'es'));

const DEFAULT_CODE = '+52';

/** Acepta "+<código> <hasta 10 dígitos>"; cualquier otro formato (datos viejos sin código) cae al código por defecto. */
function parsePhone(value: string | null | undefined): { code: string; number: string } {
  const raw = (value ?? '').trim();
  const match = raw.match(/^(\+\d{1,3})\s*(\d{0,10})$/);
  if (match) return { code: match[1]!, number: match[2]! };
  return { code: DEFAULT_CODE, number: raw.replace(/\D/g, '').slice(0, 10) };
}

function combine(code: string, number: string): string {
  return number ? `${code} ${number}` : '';
}

interface PhoneFieldProps {
  label?: string;
  error?: string;
  required?: boolean;
  value: string | null | undefined;
  onChange: (value: string) => void;
}

/** Campo compuesto: código de país (lista fija) + número local, forzado a solo dígitos y máx. 10. */
export function PhoneField({ label = 'Teléfono', error, required, value, onChange }: PhoneFieldProps) {
  const { code, number } = parsePhone(value);

  return (
    <label className="block text-sm">
      <span className="mb-1 block font-medium text-slate-700">
        {label}
        {required && <span className="text-red-500"> *</span>}
      </span>
      <div className="flex gap-2">
        <select
          aria-label="Código de país"
          className={`${BASE_CLASSES} w-44 shrink-0 ${error ? ERROR_CLASSES : ''}`}
          value={code}
          onChange={(event) => onChange(combine(event.target.value, number))}
        >
          {COUNTRY_CODES.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <input
          aria-label="Número de teléfono"
          type="tel"
          inputMode="numeric"
          maxLength={10}
          placeholder="10 dígitos"
          className={`${BASE_CLASSES} min-w-0 flex-1 ${error ? ERROR_CLASSES : ''}`}
          value={number}
          onChange={(event) => onChange(combine(code, event.target.value.replace(/\D/g, '').slice(0, 10)))}
        />
      </div>
      {error && <span className="mt-1 block text-xs text-red-600">{error}</span>}
    </label>
  );
}
