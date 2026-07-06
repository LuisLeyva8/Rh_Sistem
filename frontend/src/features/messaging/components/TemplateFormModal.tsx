import { useEffect, useState } from 'react';
import type { MessageChannel, MessageTemplateCreate, MessageTemplateRead } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { SelectField, TextAreaField, TextField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';
import { MESSAGE_CHANNEL_LABELS, toOptions } from '../../candidates/types';
import { maxLengthError, slugError } from '../../../shared/utils/validation';

const MAX_CODE = 100;
const MAX_NAME = 200;
const MAX_SUBJECT = 500;
const MAX_BODY = 20000;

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

  useEffect(() => {
    if (!open) return;
    setCode(template?.code ?? '');
    setName(template?.name ?? '');
    setChannel(template?.channel ?? 'email');
    setSubject(template?.subject ?? '');
    setBody(template?.body ?? '');
  }, [open, template]);

  const close = () => {
    setCode('');
    setName('');
    setChannel('email');
    setSubject('');
    setBody('');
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
    <Modal open={open} onClose={close} title={template ? 'Editar plantilla' : 'Nueva plantilla'}>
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
