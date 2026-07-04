import { useState, type FormEvent } from 'react';
import { Button } from '../shared/components/Button';
import { TextField } from '../shared/components/FormField';
import { loginWithPassword } from './keycloak';

interface LoginFormProps {
  onSuccess: () => void;
  submitLabel?: string;
}

/** Formulario de login propio (Direct Access Grant contra Keycloak). */
export function LoginForm({ onSuccess, submitLabel = 'Iniciar sesión' }: LoginFormProps) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await loginWithPassword(username, password);
      onSuccess();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo iniciar sesión');
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={(event) => void handleSubmit(event)} className="space-y-4">
      <TextField
        label="Usuario o correo"
        autoComplete="username"
        required
        value={username}
        onChange={(event) => setUsername(event.target.value)}
      />
      <TextField
        label="Contraseña"
        type="password"
        autoComplete="current-password"
        required
        value={password}
        onChange={(event) => setPassword(event.target.value)}
      />
      {error && <p className="text-sm text-red-600">{error}</p>}
      <Button type="submit" className="w-full" loading={loading}>
        {submitLabel}
      </Button>
    </form>
  );
}
