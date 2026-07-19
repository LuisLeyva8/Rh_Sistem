import { useState } from 'react';
import type { TenantAdminCreate } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { TextField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';
import { PhoneField } from '../../../shared/components/PhoneField';
import { emailError, isValidEmail, maxLengthError } from '../../../shared/utils/validation';

const MAX_FULL_NAME = 200;
const MAX_PASSWORD = 128;

interface TenantAdminFormModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (payload: TenantAdminCreate) => void;
  submitting: boolean;
}

export function TenantAdminFormModal({ open, onClose, onSubmit, submitting }: TenantAdminFormModalProps) {
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [phone, setPhone] = useState('');
  const [temporaryPassword, setTemporaryPassword] = useState('');
  const [requirePasswordChange, setRequirePasswordChange] = useState(true);

  const reset = () => {
    setEmail('');
    setFullName('');
    setPhone('');
    setTemporaryPassword('');
    setRequirePasswordChange(true);
  };

  const close = () => {
    reset();
    onClose();
  };

  const canSubmit =
    email.trim() &&
    isValidEmail(email) &&
    fullName.trim() &&
    fullName.length <= MAX_FULL_NAME &&
    (temporaryPassword.length === 0 ||
      (temporaryPassword.length >= 8 && temporaryPassword.length <= MAX_PASSWORD));

  return (
    <Modal open={open} onClose={close} title="Crear administrador de empresa">
      <div className="space-y-4">
        <TextField
          label="Correo"
          type="email"
          required
          value={email}
          error={emailError(email)}
          onChange={(event) => setEmail(event.target.value)}
        />
        <TextField
          label="Nombre completo"
          required
          maxLength={MAX_FULL_NAME}
          value={fullName}
          error={maxLengthError(fullName, MAX_FULL_NAME, 'Nombre')}
          onChange={(event) => setFullName(event.target.value)}
        />
        <PhoneField value={phone} onChange={setPhone} />
        <TextField
          label="Contraseña temporal"
          maxLength={MAX_PASSWORD}
          placeholder="Vacío = se genera y envía por correo automáticamente"
          value={temporaryPassword}
          onChange={(event) => setTemporaryPassword(event.target.value)}
        />
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input
            type="checkbox"
            checked={requirePasswordChange}
            onChange={(event) => setRequirePasswordChange(event.target.checked)}
          />
          Pedir cambio de contraseña en el primer acceso
        </label>
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <Button type="button" variant="secondary" onClick={close}>
            Cancelar
          </Button>
          <Button
            type="button"
            disabled={!canSubmit}
            loading={submitting}
            onClick={() =>
              onSubmit({
                email: email.trim(),
                full_name: fullName.trim(),
                phone: phone.trim() || null,
                temporary_password: temporaryPassword.trim() || null,
                require_password_change: requirePasswordChange,
              })
            }
          >
            Crear administrador
          </Button>
        </div>
      </div>
    </Modal>
  );
}
