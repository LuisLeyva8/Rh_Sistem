import { useState } from 'react';
import type { UserRead, UserUpdate } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { TextField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';

interface EditUserModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (payload: UserUpdate) => void;
  submitting: boolean;
  user?: UserRead;
}

export function EditUserModal({ open, onClose, onSubmit, submitting, user }: EditUserModalProps) {
  const [fullName, setFullName] = useState(user?.full_name ?? '');
  const [phone, setPhone] = useState(user?.phone ?? '');
  const [canCreateVacancies, setCanCreateVacancies] = useState(
    Boolean(user?.permissions?.can_create_vacancies),
  );

  const close = () => {
    setFullName('');
    setPhone('');
    setCanCreateVacancies(false);
    onClose();
  };

  return (
    <Modal open={open} onClose={close} title="Editar usuario">
      <div className="space-y-4">
        <TextField label="Nombre completo" required value={fullName} onChange={(event) => setFullName(event.target.value)} />
        <TextField label="Teléfono" value={phone ?? ''} onChange={(event) => setPhone(event.target.value)} />
        {user?.role === 'rh' && (
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={canCreateVacancies}
              onChange={(event) => setCanCreateVacancies(event.target.checked)}
            />
            Puede crear vacantes
          </label>
        )}
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <Button type="button" variant="secondary" onClick={close}>
            Cancelar
          </Button>
          <Button
            type="button"
            disabled={!fullName.trim()}
            loading={submitting}
            onClick={() =>
              onSubmit({
                full_name: fullName.trim(),
                phone: phone.trim() || null,
                ...(user?.role === 'rh'
                  ? { permissions: { ...user.permissions, can_create_vacancies: canCreateVacancies } }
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
