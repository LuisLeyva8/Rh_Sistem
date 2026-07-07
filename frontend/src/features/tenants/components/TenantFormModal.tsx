import { useEffect, useState } from 'react';
import type { TenantRead, TenantStatus } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { SelectField, TextField } from '../../../shared/components/FormField';
import { KeyValueEditor } from '../../../shared/components/KeyValueEditor';
import { Modal } from '../../../shared/components/Modal';
import { TENANT_STATUS_LABELS } from '../../../shared/utils/labels';
import { objectFromRows, rowsFromObject, type KeyValueRow } from '../../../shared/utils/keyValueJson';
import { HEX_COLOR_PATTERN, hexColorError, maxLengthError } from '../../../shared/utils/validation';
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
  primary_color: string | null;
  secondary_color: string | null;
  settings: Record<string, unknown>;
}

const DEFAULT_PRIMARY_COLOR = '#4F46E5';
const DEFAULT_SECONDARY_COLOR = '#0EA5E9';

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
  const [primaryColor, setPrimaryColor] = useState(tenant?.primary_color ?? DEFAULT_PRIMARY_COLOR);
  const [secondaryColor, setSecondaryColor] = useState(tenant?.secondary_color ?? DEFAULT_SECONDARY_COLOR);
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
    setPrimaryColor(tenant?.primary_color ?? DEFAULT_PRIMARY_COLOR);
    setSecondaryColor(tenant?.secondary_color ?? DEFAULT_SECONDARY_COLOR);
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
    setPrimaryColor(DEFAULT_PRIMARY_COLOR);
    setSecondaryColor(DEFAULT_SECONDARY_COLOR);
    setSettingsRows([]);
    setSettingsError('');
  };

  const close = () => {
    reset();
    onClose();
  };

  const primaryColorErr = hexColorError(primaryColor, 'Color primario');
  const secondaryColorErr = hexColorError(secondaryColor, 'Color secundario');

  const save = () => {
    if (!name.trim() || name.length > MAX_NAME || !planId || primaryColorErr || secondaryColorErr) return;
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
        primary_color: primaryColor.trim() || null,
        secondary_color: secondaryColor.trim() || null,
        settings,
      },
      logoFile,
    );
  };

  return (
    <Modal
      open={open}
      onClose={close}
      title={tenant ? 'Editar empresa' : 'Nueva empresa'}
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
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="flex items-end gap-2">
            <input
              type="color"
              value={HEX_COLOR_PATTERN.test(primaryColor) ? primaryColor : DEFAULT_PRIMARY_COLOR}
              onChange={(event) => setPrimaryColor(event.target.value)}
              className="h-9 w-10 shrink-0 cursor-pointer rounded border border-slate-200"
            />
            <div className="flex-1">
              <TextField
                label="Color primario"
                placeholder="#4F46E5"
                value={primaryColor}
                error={primaryColorErr}
                onChange={(event) => setPrimaryColor(event.target.value)}
              />
            </div>
          </div>
          <div className="flex items-end gap-2">
            <input
              type="color"
              value={HEX_COLOR_PATTERN.test(secondaryColor) ? secondaryColor : DEFAULT_SECONDARY_COLOR}
              onChange={(event) => setSecondaryColor(event.target.value)}
              className="h-9 w-10 shrink-0 cursor-pointer rounded border border-slate-200"
            />
            <div className="flex-1">
              <TextField
                label="Color secundario"
                placeholder="#0EA5E9"
                value={secondaryColor}
                error={secondaryColorErr}
                onChange={(event) => setSecondaryColor(event.target.value)}
              />
            </div>
          </div>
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
            disabled={!name.trim() || name.length > MAX_NAME || !planId || Boolean(primaryColorErr) || Boolean(secondaryColorErr)}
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
