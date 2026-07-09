import { useState, type FormEvent } from 'react';
import { api, apiErrorMessage } from '../api/client';
import { Button } from '../shared/components/Button';
import { TextField } from '../shared/components/FormField';

interface ChangePasswordFormProps {
  onSuccess: () => void;
}

/** Cambio de contraseña obligatorio (must_change_password) antes de usar la app. */
export function ChangePasswordForm({ onSuccess }: ChangePasswordFormProps) {
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);

    if (newPassword.length < 8) {
      setError('La contraseña nueva debe tener al menos 8 caracteres');
      return;
    }
    if (newPassword !== confirmPassword) {
      setError('Las contraseñas nuevas no coinciden');
      return;
    }

    setLoading(true);
    try {
      await api.post('/api/v1/me/change-password', {
        current_password: currentPassword,
        new_password: newPassword,
      });
      onSuccess();
    } catch (err) {
      setError(apiErrorMessage(err, 'No se pudo cambiar la contraseña'));
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={(event) => void handleSubmit(event)} className="space-y-4">
      <TextField
        label="Contraseña actual"
        type="password"
        autoComplete="current-password"
        required
        value={currentPassword}
        onChange={(event) => setCurrentPassword(event.target.value)}
      />
      <TextField
        label="Contraseña nueva"
        type="password"
        autoComplete="new-password"
        required
        minLength={8}
        value={newPassword}
        onChange={(event) => setNewPassword(event.target.value)}
      />
      <TextField
        label="Confirmar contraseña nueva"
        type="password"
        autoComplete="new-password"
        required
        minLength={8}
        value={confirmPassword}
        onChange={(event) => setConfirmPassword(event.target.value)}
      />
      {error && <p className="text-sm text-red-600">{error}</p>}
      <Button type="submit" className="w-full" loading={loading}>
        Cambiar contraseña
      </Button>
    </form>
  );
}
