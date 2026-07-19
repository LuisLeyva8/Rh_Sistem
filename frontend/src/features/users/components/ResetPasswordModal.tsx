import { useState } from 'react';
import type { PasswordReset, UserRead } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { TextField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';

interface ResetPasswordModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (payload: PasswordReset) => void;
  submitting: boolean;
  user?: UserRead;
}

export function ResetPasswordModal({ open, onClose, onSubmit, submitting, user }: ResetPasswordModalProps) {
  const [temporaryPassword, setTemporaryPassword] = useState('');
  const [requirePasswordChange, setRequirePasswordChange] = useState(true);

  const reset = () => {
    setTemporaryPassword('');
    setRequirePasswordChange(true);
  };

  const close = () => {
    reset();
    onClose();
  };

  return (
    <Modal open={open} onClose={close} title="Restablecer contraseña">
      <div className="space-y-4">
        {user && (
          <p className="break-words text-sm text-slate-600">
            Usuario: <span className="font-medium text-slate-800">{user.full_name}</span>
          </p>
        )}
        <TextField
          label="Nueva contraseña temporal"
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
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <Button type="button" variant="secondary" onClick={close}>
            Cancelar
          </Button>
          <Button
            type="button"
            disabled={temporaryPassword.length > 0 && temporaryPassword.length < 8}
            loading={submitting}
            onClick={() =>
              onSubmit({
                temporary_password: temporaryPassword.trim() || null,
                require_password_change: requirePasswordChange,
              })
            }
          >
            Restablecer
          </Button>
        </div>
      </div>
    </Modal>
  );
}
