import { useEffect, useState } from 'react';
import type { EmailDesign, MessageChannel, MessageTemplateCreate, MessageTemplateRead } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { SelectField, TextAreaField, TextField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';
import { MESSAGE_CHANNEL_LABELS, toOptions } from '../../candidates/types';
import { maxLengthError, slugError } from '../../../shared/utils/validation';

const MAX_CODE = 100;
const MAX_NAME = 200;
const MAX_SUBJECT = 500;
const MAX_BODY = 20000;

const DESIGN_OPTIONS: { value: EmailDesign; label: string; description: string }[] = [
  { value: 'classic', label: 'Clásico', description: 'Tarjeta centrada, logo arriba, botón debajo del texto.' },
  { value: 'modern', label: 'Moderno', description: 'Encabezado a color de fondo, botón destacado.' },
  { value: 'minimal', label: 'Minimalista', description: 'Sin banda de color, enlace de texto en vez de botón.' },
];

/** Mini-preview con paleta genérica de la app; el correo real usa los colores del tenant. */
function DesignPreview({ design }: { design: EmailDesign }) {
  if (design === 'modern') {
    return (
      <div className="overflow-hidden rounded-md border border-slate-200">
        <div className="h-5 bg-indigo-600" />
        <div className="space-y-1 p-2">
          <div className="h-1.5 w-4/5 rounded bg-slate-200" />
          <div className="h-1.5 w-3/5 rounded bg-slate-200" />
          <div className="mt-1.5 h-3 w-14 rounded bg-sky-500" />
        </div>
      </div>
    );
  }
  if (design === 'minimal') {
    return (
      <div className="rounded-md border border-slate-200 p-2">
        <div className="mb-1.5 h-1 w-8 bg-sky-500" />
        <div className="space-y-1">
          <div className="h-1.5 w-4/5 rounded bg-slate-200" />
          <div className="h-1.5 w-3/5 rounded bg-slate-200" />
        </div>
        <div className="mt-1.5 h-1.5 w-14 rounded bg-indigo-600" />
      </div>
    );
  }
  return (
    <div className="rounded-md border border-t-4 border-slate-200 border-t-indigo-600 p-2">
      <div className="mx-auto mb-1.5 h-2 w-2 rounded-full bg-slate-300" />
      <div className="space-y-1">
        <div className="h-1.5 w-4/5 rounded bg-slate-200" />
        <div className="mx-auto h-1.5 w-3/5 rounded bg-slate-200" />
      </div>
      <div className="mx-auto mt-1.5 h-3 w-14 rounded bg-indigo-600" />
    </div>
  );
}

interface TemplateFormModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (payload: MessageTemplateCreate) => void;
  submitting: boolean;
  template?: MessageTemplateRead;
}

export function TemplateFormModal({ open, onClose, onSubmit, submitting, template }: TemplateFormModalProps) {
  const [code, setCode] = useState(template?.code ?? '');
  const [name, setName] = useState(template?.name ?? '');
  const [channel, setChannel] = useState<MessageChannel>(template?.channel ?? 'email');
  const [subject, setSubject] = useState(template?.subject ?? '');
  const [body, setBody] = useState(template?.body ?? '');
  const [design, setDesign] = useState<EmailDesign>(template?.design ?? 'classic');

  useEffect(() => {
    if (!open) return;
    setCode(template?.code ?? '');
    setName(template?.name ?? '');
    setChannel(template?.channel ?? 'email');
    setSubject(template?.subject ?? '');
    setBody(template?.body ?? '');
    setDesign(template?.design ?? 'classic');
  }, [open, template]);

  const close = () => {
    setCode('');
    setName('');
    setChannel('email');
    setSubject('');
    setBody('');
    setDesign('classic');
    onClose();
  };

  const canSubmit =
    code.trim() &&
    !slugError(code) &&
    code.length <= MAX_CODE &&
    name.trim() &&
    name.length <= MAX_NAME &&
    subject.length <= MAX_SUBJECT &&
    body.trim() &&
    body.length <= MAX_BODY;

  return (
    <Modal
      open={open}
      onClose={close}
      title={template ? 'Editar plantilla' : 'Nueva plantilla'}
      maxWidthClassName="max-w-xl"
    >
      <div className="space-y-4">
        <TextField
          label="Código"
          required
          disabled={Boolean(template)}
          maxLength={MAX_CODE}
          placeholder="Ej. invite_psychometric"
          value={code}
          error={slugError(code, 'Código') ?? maxLengthError(code, MAX_CODE, 'Código')}
          onChange={(event) => setCode(event.target.value)}
        />
        <TextField
          label="Nombre"
          required
          maxLength={MAX_NAME}
          value={name}
          error={maxLengthError(name, MAX_NAME, 'Nombre')}
          onChange={(event) => setName(event.target.value)}
        />
        <SelectField
          label="Canal"
          options={toOptions(MESSAGE_CHANNEL_LABELS)}
          value={channel}
          onChange={(event) => setChannel(event.target.value as MessageChannel)}
        />
        {channel === 'email' && (
          <TextField
            label="Asunto"
            maxLength={MAX_SUBJECT}
            value={subject}
            error={maxLengthError(subject, MAX_SUBJECT, 'Asunto')}
            onChange={(event) => setSubject(event.target.value)}
          />
        )}
        {channel === 'email' && (
          <div>
            <span className="mb-1 block text-sm font-medium text-slate-700">Diseño del correo</span>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
              {DESIGN_OPTIONS.map((option) => (
                <button
                  key={option.value}
                  type="button"
                  onClick={() => setDesign(option.value)}
                  title={option.description}
                  className={`rounded-md border-2 p-2 text-left transition ${
                    design === option.value ? 'border-indigo-500 bg-indigo-50' : 'border-transparent hover:border-slate-200'
                  }`}
                >
                  <DesignPreview design={option.value} />
                  <span className="mt-1.5 block text-xs font-medium text-slate-700">{option.label}</span>
                </button>
              ))}
            </div>
          </div>
        )}
        <TextAreaField
          label="Cuerpo del mensaje"
          required
          rows={6}
          maxLength={MAX_BODY}
          placeholder="Usa $placeholders como $magic_link, $candidate_name…"
          value={body}
          error={maxLengthError(body, MAX_BODY, 'Cuerpo')}
          onChange={(event) => setBody(event.target.value)}
        />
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
                code: code.trim(),
                name: name.trim(),
                channel,
                subject: channel === 'email' ? subject.trim() || null : null,
                body: body.trim(),
                design,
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
