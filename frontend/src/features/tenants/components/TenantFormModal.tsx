import { useEffect, useState } from 'react';
import type { TenantRead, TenantStatus } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { SelectField, TextField } from '../../../shared/components/FormField';
import { KeyValueEditor } from '../../../shared/components/KeyValueEditor';
import { Modal } from '../../../shared/components/Modal';
import { TENANT_STATUS_LABELS } from '../../../shared/utils/labels';
import { objectFromRows, rowsFromObject, type KeyValueRow } from '../../../shared/utils/keyValueJson';
import { maxLengthError } from '../../../shared/utils/validation';
import { usePlans } from '../../plans/hooks/usePlans';
import { toOptions } from '../../candidates/types';

const MAX_NAME = 200;

/** Campos comunes a alta/edición; el padre arma `TenantCreate`/`TenantUpdate` según el caso. */
export interface TenantFormValues {
  name: string;
  legal_name: string | null;
  plan_id: string;
  status?: TenantStatus;
  subscription_expires_at: string | null;
  settings: Record<string, unknown>;
}

interface TenantFormModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (payload: TenantFormValues, logoFile: File | null) => void;
  submitting: boolean;
  tenant?: TenantRead;
}

/** `settings` no tiene schema fijo por tenant en el Swagger: se edita como filas clave-valor tipadas. */
export function TenantFormModal({ open, onClose, onSubmit, submitting, tenant }: TenantFormModalProps) {
  const { data: plans } = usePlans();
  const [name, setName] = useState(tenant?.name ?? '');
  const [legalName, setLegalName] = useState(tenant?.legal_name ?? '');
  const [logoFile, setLogoFile] = useState<File | null>(null);
  const [planId, setPlanId] = useState(tenant?.plan_id ?? '');
  const [status, setStatus] = useState<TenantStatus>(tenant?.status ?? 'active');
  const [expiresAt, setExpiresAt] = useState(tenant?.subscription_expires_at ? tenant.subscription_expires_at.slice(0, 10) : '');
  const [settingsRows, setSettingsRows] = useState<KeyValueRow[]>(rowsFromObject(tenant?.settings));
  const [settingsError, setSettingsError] = useState('');

  useEffect(() => {
    if (!open) return;
    setName(tenant?.name ?? '');
    setLegalName(tenant?.legal_name ?? '');
    setLogoFile(null);
    setPlanId(tenant?.plan_id ?? '');
    setStatus(tenant?.status ?? 'active');
    setExpiresAt(tenant?.subscription_expires_at ? tenant.subscription_expires_at.slice(0, 10) : '');
    setSettingsRows(rowsFromObject(tenant?.settings));
    setSettingsError('');
  }, [open, tenant]);

  const reset = () => {
    setName('');
    setLegalName('');
    setLogoFile(null);
    setPlanId('');
    setStatus('active');
    setExpiresAt('');
    setSettingsRows([]);
    setSettingsError('');
  };

  const close = () => {
    reset();
    onClose();
  };

  const save = () => {
    if (!name.trim() || name.length > MAX_NAME || !planId) return;
    const { value: settings, error } = objectFromRows(settingsRows);
    if (error) {
      setSettingsError(error);
      return;
    }
    setSettingsError('');
    onSubmit(
      {
        name: name.trim(),
        legal_name: legalName.trim() || null,
        plan_id: planId,
        status: tenant ? status : undefined,
        subscription_expires_at: expiresAt ? `${expiresAt}T00:00:00` : null,
        settings,
      },
      logoFile,
    );
  };

  return (
    <Modal open={open} onClose={close} title={tenant ? 'Editar empresa' : 'Nueva empresa'}>
      <div className="space-y-4">
        <TextField
          label="Nombre"
          required
          maxLength={MAX_NAME}
          value={name}
          error={maxLengthError(name, MAX_NAME, 'Nombre')}
          onChange={(event) => setName(event.target.value)}
        />
        <TextField label="Razón social" value={legalName ?? ''} onChange={(event) => setLegalName(event.target.value)} />
        <div>
          <label className="mb-1 block text-sm font-medium text-slate-700">Logo</label>
          {tenant?.logo_url && !logoFile && (
            <img src={tenant.logo_url} alt="Logo actual" className="mb-2 h-12 w-12 rounded object-contain" />
          )}
          <input
            type="file"
            accept="image/png,image/jpeg"
            onChange={(event) => setLogoFile(event.target.files?.[0] ?? null)}
            className="block w-full text-sm text-slate-600 file:mr-3 file:rounded-md file:border-0 file:bg-indigo-50 file:px-3 file:py-2 file:text-sm file:font-medium file:text-indigo-700 hover:file:bg-indigo-100"
          />
        </div>
        <SelectField
          label="Plan"
          required
          placeholder="Selecciona…"
          options={(plans?.items ?? []).map((p) => ({ value: p.id, label: p.name }))}
          value={planId}
          onChange={(event) => setPlanId(event.target.value)}
        />
        {tenant && (
          <SelectField
            label="Estado"
            options={toOptions(TENANT_STATUS_LABELS)}
            value={status}
            onChange={(event) => setStatus(event.target.value as TenantStatus)}
          />
        )}
        <TextField
          label="Vencimiento de suscripción"
          type="date"
          value={expiresAt}
          onChange={(event) => setExpiresAt(event.target.value)}
        />
        <KeyValueEditor label="Configuración" rows={settingsRows} onChange={setSettingsRows} error={settingsError} />
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <Button type="button" variant="secondary" onClick={close}>
            Cancelar
          </Button>
          <Button
            type="button"
            disabled={!name.trim() || name.length > MAX_NAME || !planId}
            loading={submitting}
            onClick={save}
          >
            Guardar
          </Button>
        </div>
      </div>
    </Modal>
  );
}
