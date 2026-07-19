import { useState } from 'react';
import type { UserCreate } from '../../../api/types';
import { ROLE_LABELS } from '../../../auth/roles';
import { Button } from '../../../shared/components/Button';
import { SelectField, TextField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';
import { PhoneField } from '../../../shared/components/PhoneField';
import { emailError, isValidEmail, maxLengthError } from '../../../shared/utils/validation';

const MAX_FULL_NAME = 200;
const MAX_PASSWORD = 128;

const ROLE_OPTIONS = [
  { value: 'rh', label: ROLE_LABELS.rh },
  { value: 'interviewer', label: ROLE_LABELS.interviewer },
];

interface UserFormModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (payload: UserCreate) => void;
  submitting: boolean;
}

/** Solo alta de personal operativo (rh/interviewer); edición usa UserUpdate por separado. */
export function UserFormModal({ open, onClose, onSubmit, submitting }: UserFormModalProps) {
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [phone, setPhone] = useState('');
  const [role, setRole] = useState<UserCreate['role']>('rh');
  const [temporaryPassword, setTemporaryPassword] = useState('');
  const [requirePasswordChange, setRequirePasswordChange] = useState(true);
  const [canCreateVacancies, setCanCreateVacancies] = useState(true);

  const reset = () => {
    setEmail('');
    setFullName('');
    setPhone('');
    setRole('rh');
    setTemporaryPassword('');
    setRequirePasswordChange(true);
    setCanCreateVacancies(true);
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
    <Modal open={open} onClose={close} title="Nuevo usuario">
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
        <SelectField
          label="Rol"
          required
          options={ROLE_OPTIONS}
          value={role}
          onChange={(event) => setRole(event.target.value as UserCreate['role'])}
        />
        {role === 'rh' && (
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={canCreateVacancies}
              onChange={(event) => setCanCreateVacancies(event.target.checked)}
            />
            Puede crear vacantes
          </label>
        )}
        <TextField
          label="Contraseña temporal"
          type="text"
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
                role,
                permissions: role === 'rh' ? { can_create_vacancies: canCreateVacancies } : null,
                temporary_password: temporaryPassword.trim() || null,
                require_password_change: requirePasswordChange,
              })
            }
          >
            Crear usuario
          </Button>
        </div>
      </div>
    </Modal>
  );
}
