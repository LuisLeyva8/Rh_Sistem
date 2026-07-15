import type { InputHTMLAttributes, ReactNode, SelectHTMLAttributes, TextareaHTMLAttributes } from 'react';
import { forwardRef } from 'react';

interface FieldWrapperProps {
  label: string;
  error?: string;
  required?: boolean;
  children: ReactNode;
}

/** Wrapper de campo: label + control + error inline (validación Zod). */
export function FieldWrapper({ label, error, required, children }: FieldWrapperProps) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block font-medium text-[var(--rc-subtitle-color)]">
        {label}
        {required && <span className="text-red-500"> *</span>}
      </span>
      {children}
      {error && <span className="mt-1 block text-xs text-red-600">{error}</span>}
    </label>
  );
}

export const CONTROL_CLASSES =
  "w-full rounded-[var(--rc-radius)] [background:var(--rc-surface-bg)] [border:var(--rc-surface-border)] px-3 py-2 text-sm text-[var(--rc-input-text)] placeholder:text-slate-400 shadow-[var(--rc-shadow-sm)] backdrop-blur-[var(--rc-blur)] focus:border-[var(--rc-accent)] focus:outline-none focus:ring-1 focus:ring-[var(--rc-accent)] disabled:bg-slate-50 disabled:text-slate-400";
export const ERROR_CLASSES = 'border-red-400 focus:border-red-500 focus:ring-red-500';

interface TextFieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  error?: string;
}

const DATE_LIKE_TYPES = new Set(['date', 'datetime-local', 'time', 'month', 'week']);

export const TextField = forwardRef<HTMLInputElement, TextFieldProps>(function TextField(
  { label, error, required, className = '', onClick, ...rest },
  ref,
) {
  // Firefox solo abre el selector al hacer click en el ícono; forzamos showPicker()
  // para que el click en cualquier parte del campo lo despliegue (paridad con Chrome/Edge).
  const isDateLike = typeof rest.type === 'string' && DATE_LIKE_TYPES.has(rest.type);

  return (
    <FieldWrapper label={label} error={error} required={required}>
      <input
        ref={ref}
        className={`${CONTROL_CLASSES} ${error ? ERROR_CLASSES : ''} ${className}`}
        onClick={(event) => {
          if (isDateLike && !rest.disabled && !rest.readOnly) {
            try {
              event.currentTarget.showPicker?.();
            } catch {
              // Ignora: algunos navegadores lanzan si no hay activación de usuario válida.
            }
          }
          onClick?.(event);
        }}
        {...rest}
      />
    </FieldWrapper>
  );
});

interface SelectFieldProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label: string;
  error?: string;
  options: { value: string; label: string }[];
  /** Texto de la opción vacía; si se omite, no hay opción vacía. */
  placeholder?: string;
}

export const SelectField = forwardRef<HTMLSelectElement, SelectFieldProps>(function SelectField(
  { label, error, required, options, placeholder, className = '', ...rest },
  ref,
) {
  return (
    <FieldWrapper label={label} error={error} required={required}>
      <select
        ref={ref}
        className={`${CONTROL_CLASSES} ${error ? ERROR_CLASSES : ''} ${className}`}
        {...rest}
      >
        {placeholder !== undefined && <option value="">{placeholder}</option>}
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </FieldWrapper>
  );
});

interface TextAreaFieldProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  label: string;
  error?: string;
}

export const TextAreaField = forwardRef<HTMLTextAreaElement, TextAreaFieldProps>(
  function TextAreaField({ label, error, required, className = '', rows = 4, ...rest }, ref) {
    return (
      <FieldWrapper label={label} error={error} required={required}>
        <textarea
          ref={ref}
          rows={rows}
          className={`${CONTROL_CLASSES} ${error ? ERROR_CLASSES : ''} ${className}`}
          {...rest}
        />
      </FieldWrapper>
    );
  },
);
