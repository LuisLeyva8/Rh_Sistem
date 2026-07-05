import { useState } from 'react';
import type { PlanCreate, PlanRead } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { TextAreaField, TextField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';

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
  const cleaned = raw.replace(/[eE+-]/g, '');
  const [intPart = '', ...decimalParts] = cleaned.split('.');
  const truncatedInt = intPart.slice(0, MAX_PRICE_DIGITS);
  if (decimalParts.length === 0) return truncatedInt;
  return `${truncatedInt}.${decimalParts.join('').slice(0, 2)}`;
}

/** `limits` se edita como JSON crudo: el backend no expone un schema fijo de límites por plan. */
export function PlanFormModal({ open, onClose, onSubmit, submitting, plan }: PlanFormModalProps) {
  const [name, setName] = useState(plan?.name ?? '');
  const [description, setDescription] = useState(plan?.description ?? '');
  const [priceMonthly, setPriceMonthly] = useState(plan?.price_monthly ?? '');
  const [limitsText, setLimitsText] = useState(JSON.stringify(plan?.limits ?? {}, null, 2));
  const [limitsError, setLimitsError] = useState('');
  const [isActive, setIsActive] = useState(plan?.is_active ?? true);

  const reset = () => {
    setName('');
    setDescription('');
    setPriceMonthly('');
    setLimitsText('{}');
    setLimitsError('');
    setIsActive(true);
  };

  const close = () => {
    reset();
    onClose();
  };

  const save = () => {
    if (!name.trim()) return;
    let limits: Record<string, unknown>;
    try {
      limits = limitsText.trim() ? JSON.parse(limitsText) : {};
    } catch {
      setLimitsError('JSON inválido');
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
    <Modal open={open} onClose={close} title={plan ? 'Editar plan' : 'Nuevo plan'}>
      <div className="space-y-4">
        <TextField label="Nombre" required value={name} onChange={(event) => setName(event.target.value)} />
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
        <TextAreaField
          label="Límites (JSON)"
          rows={5}
          value={limitsText}
          onChange={(event) => setLimitsText(event.target.value)}
          error={limitsError}
        />
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input type="checkbox" checked={isActive} onChange={(event) => setIsActive(event.target.checked)} />
          Plan activo
        </label>
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <Button type="button" variant="secondary" onClick={close}>
            Cancelar
          </Button>
          <Button type="button" disabled={!name.trim()} loading={submitting} onClick={save}>
            Guardar
          </Button>
        </div>
      </div>
    </Modal>
  );
}
