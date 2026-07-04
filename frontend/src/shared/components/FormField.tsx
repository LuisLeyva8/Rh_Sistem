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
      <span className="mb-1 block font-medium text-slate-700">
        {label}
        {required && <span className="text-red-500"> *</span>}
      </span>
      {children}
      {error && <span className="mt-1 block text-xs text-red-600">{error}</span>}
    </label>
  );
}

const CONTROL_CLASSES =
  'w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 disabled:bg-slate-50 disabled:text-slate-400';
const ERROR_CLASSES = 'border-red-400 focus:border-red-500 focus:ring-red-500';

interface TextFieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  error?: string;
}

export const TextField = forwardRef<HTMLInputElement, TextFieldProps>(function TextField(
  { label, error, required, className = '', ...rest },
  ref,
) {
  return (
    <FieldWrapper label={label} error={error} required={required}>
      <input
        ref={ref}
        className={`${CONTROL_CLASSES} ${error ? ERROR_CLASSES : ''} ${className}`}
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
