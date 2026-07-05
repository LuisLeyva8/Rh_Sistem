import { useState } from 'react';
import type { TenantRead, TenantStatus } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { SelectField, TextAreaField, TextField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';
import { TENANT_STATUS_LABELS } from '../../../shared/utils/labels';
import { usePlans } from '../../plans/hooks/usePlans';
import { toOptions } from '../../candidates/types';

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

/** `settings` se edita como JSON crudo: no hay schema fijo por tenant en el Swagger. */
export function TenantFormModal({ open, onClose, onSubmit, submitting, tenant }: TenantFormModalProps) {
  const { data: plans } = usePlans();
  const [name, setName] = useState(tenant?.name ?? '');
  const [legalName, setLegalName] = useState(tenant?.legal_name ?? '');
  const [logoFile, setLogoFile] = useState<File | null>(null);
  const [planId, setPlanId] = useState(tenant?.plan_id ?? '');
  const [status, setStatus] = useState<TenantStatus>(tenant?.status ?? 'active');
  const [expiresAt, setExpiresAt] = useState(tenant?.subscription_expires_at ? tenant.subscription_expires_at.slice(0, 10) : '');
  const [settingsText, setSettingsText] = useState(JSON.stringify(tenant?.settings ?? {}, null, 2));
  const [settingsError, setSettingsError] = useState('');

  const reset = () => {
    setName('');
    setLegalName('');
    setLogoFile(null);
    setPlanId('');
    setStatus('active');
    setExpiresAt('');
    setSettingsText('{}');
    setSettingsError('');
  };

  const close = () => {
    reset();
    onClose();
  };

  const save = () => {
    if (!name.trim() || !planId) return;
    let settings: Record<string, unknown>;
    try {
      settings = settingsText.trim() ? JSON.parse(settingsText) : {};
    } catch {
      setSettingsError('JSON inválido');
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
        <TextField label="Nombre" required value={name} onChange={(event) => setName(event.target.value)} />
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
        <TextAreaField
          label="Configuración (JSON)"
          rows={4}
          value={settingsText}
          onChange={(event) => setSettingsText(event.target.value)}
          error={settingsError}
        />
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <Button type="button" variant="secondary" onClick={close}>
            Cancelar
          </Button>
          <Button type="button" disabled={!name.trim() || !planId} loading={submitting} onClick={save}>
            Guardar
          </Button>
        </div>
      </div>
    </Modal>
  );
}
