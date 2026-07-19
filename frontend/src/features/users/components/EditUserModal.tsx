import { useEffect, useState } from 'react';
import type { Role, UserRead, UserUpdate } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { SelectField, TextField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';
import { PhoneField } from '../../../shared/components/PhoneField';
import { emailError, isValidEmail, maxLengthError } from '../../../shared/utils/validation';

const MAX_FULL_NAME = 200;
const MAX_PASSWORD = 128;

interface EditUserModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (payload: UserUpdate) => void;
  submitting: boolean;
  user?: UserRead;
  /** Roles que quien edita puede asignar (varía según sea tenant_admin o super_admin). */
  roleOptions: { value: string; label: string }[];
}

export function EditUserModal({ open, onClose, onSubmit, submitting, user, roleOptions }: EditUserModalProps) {
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [phone, setPhone] = useState('');
  const [role, setRole] = useState<Role | ''>('');
  const [canCreateVacancies, setCanCreateVacancies] = useState(false);
  const [changePassword, setChangePassword] = useState(false);
  const [temporaryPassword, setTemporaryPassword] = useState('');
  const [requirePasswordChange, setRequirePasswordChange] = useState(true);

  useEffect(() => {
    if (open && user) {
      setEmail(user.email);
      setFullName(user.full_name);
      setPhone(user.phone ?? '');
      setRole(user.role);
      setCanCreateVacancies(Boolean(user.permissions?.can_create_vacancies));
      setChangePassword(false);
      setTemporaryPassword('');
      setRequirePasswordChange(true);
    }
  }, [open, user]);

  const canSubmit =
    email.trim() &&
    isValidEmail(email) &&
    fullName.trim() &&
    fullName.length <= MAX_FULL_NAME &&
    role &&
    (!changePassword ||
      temporaryPassword.length === 0 ||
      (temporaryPassword.length >= 8 && temporaryPassword.length <= MAX_PASSWORD));

  return (
    <Modal open={open} onClose={onClose} title="Editar usuario">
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
          options={roleOptions}
          value={role}
          onChange={(event) => setRole(event.target.value as Role)}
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
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input
            type="checkbox"
            checked={changePassword}
            onChange={(event) => setChangePassword(event.target.checked)}
          />
          Asignar nueva contraseña temporal
        </label>
        {changePassword && (
          <>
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
              Pedir cambio de contraseña en el próximo acceso
            </label>
          </>
        )}
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <Button type="button" variant="secondary" onClick={onClose}>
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
                role: role as Role,
                ...(role === 'rh'
                  ? { permissions: { ...user?.permissions, can_create_vacancies: canCreateVacancies } }
                  : {}),
                ...(changePassword
                  ? {
                      temporary_password: temporaryPassword.trim() || null,
                      require_password_change: requirePasswordChange,
                    }
                  : {}),
              })
            }
          >
            Guardar
          </Button>
        </div>
      </div>
    </Modal>
  );
}
