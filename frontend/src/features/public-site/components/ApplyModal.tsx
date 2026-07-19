import { CheckCircle2, Upload, X } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { apiErrorMessage } from '../../../api/client';
import { useApplyToJob } from '../hooks/usePublicJobs';

interface Props {
  vacancyId: string;
  vacancyTitle: string;
  onClose: () => void;
}

const ALLOWED_TYPES = [
  'application/pdf',
  'application/msword',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
];

export function ApplyModal({ vacancyId, vacancyTitle, onClose }: Props) {
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [website, setWebsite] = useState(''); // honeypot: debe llegar vacío
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const apply = useApplyToJob();

  function handleFile(selected: File | null) {
    if (selected && !ALLOWED_TYPES.includes(selected.type)) {
      setFileError('Formato no admitido: sube tu CV en PDF o Word.');
      setFile(null);
      return;
    }
    if (selected && selected.size > 10 * 1024 * 1024) {
      setFileError('El archivo supera el máximo de 10 MB.');
      setFile(null);
      return;
    }
    setFileError(null);
    setFile(selected);
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!file) {
      setFileError('Adjunta tu CV para postularte.');
      return;
    }
    apply.mutate({ vacancyId, fullName, email, phone, file, website });
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-2xl">
        <div className="mb-4 flex items-start justify-between">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Postularme</h2>
            <p className="text-sm text-slate-500">{vacancyTitle}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
            aria-label="Cerrar"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {apply.isSuccess ? (
          <div className="flex flex-col items-center gap-3 py-6 text-center">
            <CheckCircle2 className="h-12 w-12 text-emerald-500" aria-hidden />
            <p className="font-medium text-slate-800">¡Postulación recibida!</p>
            <p className="text-sm text-slate-500">
              La empresa revisará tu perfil y te contactará por correo si avanzas en el proceso.
            </p>
            <button
              type="button"
              onClick={onClose}
              className="mt-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
            >
              Cerrar
            </button>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-3">
            <div>
              <label className="mb-1 block text-sm font-medium text-slate-700">
                Nombre completo
              </label>
              <input
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-slate-700">Correo</label>
              <input
                required
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-slate-700">
                Teléfono (opcional)
              </label>
              <input
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
            </div>

            {/* Honeypot: invisible para una persona, visible para bots que
                rellenan todos los inputs del formulario sin mirar el CSS. */}
            <div className="sr-only" aria-hidden="true">
              <label htmlFor="website">Dejar en blanco</label>
              <input
                id="website"
                tabIndex={-1}
                autoComplete="off"
                value={website}
                onChange={(e) => setWebsite(e.target.value)}
              />
            </div>

            <div>
              <label className="mb-1 block text-sm font-medium text-slate-700">
                CV (PDF o Word, máx. 10 MB)
              </label>
              <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border-2 border-dashed border-slate-300 px-4 py-6 text-sm text-slate-500 hover:border-indigo-400 hover:text-indigo-600">
                <Upload className="h-4 w-4" aria-hidden />
                {file ? file.name : 'Selecciona tu archivo'}
                <input
                  type="file"
                  accept=".pdf,.doc,.docx"
                  className="hidden"
                  onChange={(e) => handleFile(e.target.files?.[0] ?? null)}
                />
              </label>
              {fileError && <p className="mt-1 text-xs text-red-600">{fileError}</p>}
            </div>

            {apply.isError && (
              <p className="text-sm text-red-600">
                {apiErrorMessage(apply.error, 'No pudimos enviar tu postulación')}
              </p>
            )}

            <button
              type="submit"
              disabled={apply.isPending}
              className="w-full rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {apply.isPending ? 'Enviando…' : 'Enviar postulación'}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
