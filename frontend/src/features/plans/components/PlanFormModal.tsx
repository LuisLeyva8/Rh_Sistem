import { useEffect, useState } from 'react';
import type { PlanCreate, PlanRead } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { TextAreaField, TextField } from '../../../shared/components/FormField';
import { KeyValueEditor } from '../../../shared/components/KeyValueEditor';
import { Modal } from '../../../shared/components/Modal';
import { objectFromRows, rowsFromObject, type KeyValueRow } from '../../../shared/utils/keyValueJson';
import { maxLengthError } from '../../../shared/utils/validation';

const MAX_NAME = 100;

interface PlanFormModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (payload: PlanCreate) => void;
  submitting: boolean;
  plan?: PlanRead;
}

const MAX_PRICE_DIGITS = 6;
const MAX_PRICE = 10 ** MAX_PRICE_DIGITS - 1;

function sanitizePrice(raw: string): string {
  const digitsAndDot = raw.replace(/[^\d.]/g, '');
  const [intPart = '', ...decimalParts] = digitsAndDot.split('.');
  const truncatedInt = intPart.slice(0, MAX_PRICE_DIGITS);
  if (decimalParts.length === 0) return truncatedInt;
  return `${truncatedInt}.${decimalParts.join('').slice(0, 2)}`;
}

/** `limits` no tiene schema fijo en el backend: se edita como filas clave-valor tipadas. */
export function PlanFormModal({ open, onClose, onSubmit, submitting, plan }: PlanFormModalProps) {
  const [name, setName] = useState(plan?.name ?? '');
  const [description, setDescription] = useState(plan?.description ?? '');
  const [priceMonthly, setPriceMonthly] = useState(plan?.price_monthly ?? '');
  const [limitsRows, setLimitsRows] = useState<KeyValueRow[]>(rowsFromObject(plan?.limits));
  const [limitsError, setLimitsError] = useState('');
  const [isActive, setIsActive] = useState(plan?.is_active ?? true);

  useEffect(() => {
    if (!open) return;
    setName(plan?.name ?? '');
    setDescription(plan?.description ?? '');
    setPriceMonthly(plan?.price_monthly ?? '');
    setLimitsRows(rowsFromObject(plan?.limits));
    setLimitsError('');
    setIsActive(plan?.is_active ?? true);
  }, [open, plan]);

  const reset = () => {
    setName('');
    setDescription('');
    setPriceMonthly('');
    setLimitsRows([]);
    setLimitsError('');
    setIsActive(true);
  };

  const close = () => {
    reset();
    onClose();
  };

  const save = () => {
    if (!name.trim() || name.length > MAX_NAME) return;
    const { value: limits, error } = objectFromRows(limitsRows);
    if (error) {
      setLimitsError(error);
      return;
    }
    setLimitsError('');
    onSubmit({
      name: name.trim(),
      description: description.trim() || null,
      price_monthly: priceMonthly === '' ? null : Math.min(Number(priceMonthly), MAX_PRICE),
      limits,
      is_active: isActive,
    });
  };

  return (
    <Modal
      open={open}
      onClose={close}
      title={plan ? 'Editar plan' : 'Nuevo plan'}
      maxWidthClassName="max-w-lg"
    >
      <div className="space-y-4">
        <TextField
          label="Nombre"
          required
          maxLength={MAX_NAME}
          value={name}
          error={maxLengthError(name, MAX_NAME, 'Nombre')}
          onChange={(event) => setName(event.target.value)}
        />
        <TextAreaField label="Descripción" rows={2} value={description ?? ''} onChange={(event) => setDescription(event.target.value)} />
        <TextField
          label="Precio mensual (MXN)"
          type="text"
          inputMode="decimal"
          min={0}
          maxLength={MAX_PRICE_DIGITS + 3}
          value={priceMonthly ?? ''}
          onKeyDown={(event) => {
            if (['e', 'E', '+', '-'].includes(event.key)) event.preventDefault();
          }}
          onChange={(event) => setPriceMonthly(sanitizePrice(event.target.value))}
        />
        <KeyValueEditor label="Límites" rows={limitsRows} onChange={setLimitsRows} error={limitsError} />
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input type="checkbox" checked={isActive} onChange={(event) => setIsActive(event.target.checked)} />
          Plan activo
        </label>
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <Button type="button" variant="secondary" onClick={close}>
            Cancelar
          </Button>
          <Button type="button" disabled={!name.trim() || name.length > MAX_NAME} loading={submitting} onClick={save}>
            Guardar
          </Button>
        </div>
      </div>
    </Modal>
  );
}
