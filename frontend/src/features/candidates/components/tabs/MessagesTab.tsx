import { useState } from 'react';
import { apiErrorMessage } from '../../../../api/client';
import type { CandidateRead, MessageChannel } from '../../../../api/types';
import { Badge } from '../../../../shared/components/Badge';
import { Button } from '../../../../shared/components/Button';
import { SelectField, TextAreaField, TextField } from '../../../../shared/components/FormField';
import { Skeleton } from '../../../../shared/components/Skeleton';
import { useToast } from '../../../../shared/components/Toast';
import { formatDateTime } from '../../../../shared/utils/labels';
import { useCandidateMessages, useSendCandidateMessage } from '../../hooks/useCandidateMessages';
import { MESSAGE_CHANNEL_LABELS, MESSAGE_STATUS_LABELS, MESSAGE_STATUS_TONES, toOptions } from '../../types';

export function MessagesTab({ candidate }: { candidate: CandidateRead }) {
  const { data: messages, isLoading } = useCandidateMessages(candidate.id);
  const send = useSendCandidateMessage(candidate.id);
  const { toast } = useToast();
  const [channel, setChannel] = useState<MessageChannel>('email');
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');

  const submit = () => {
    send.mutate(
      { channel, subject: channel === 'email' ? subject.trim() || null : null, body: body.trim() },
      {
        onSuccess: () => {
          setSubject('');
          setBody('');
          toast('success', 'Mensaje enviado');
        },
        onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo enviar el mensaje')),
      },
    );
  };

  return (
    <div className="space-y-6">
      <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
        <h3 className="mb-3 text-sm font-semibold text-slate-700">Enviar mensaje</h3>
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField
            label="Canal"
            options={toOptions(MESSAGE_CHANNEL_LABELS)}
            value={channel}
            onChange={(event) => setChannel(event.target.value as MessageChannel)}
          />
          {channel === 'email' && (
            <TextField label="Asunto" value={subject} onChange={(event) => setSubject(event.target.value)} />
          )}
        </div>
        <div className="mt-4">
          <TextAreaField
            label="Mensaje"
            required
            rows={4}
            value={body}
            onChange={(event) => setBody(event.target.value)}
          />
        </div>
        <div className="mt-4 flex justify-end">
          <Button disabled={!body.trim()} loading={send.isPending} onClick={submit}>
            Enviar
          </Button>
        </div>
      </section>

      <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
        <h3 className="mb-3 text-sm font-semibold text-slate-700">Historial de mensajes</h3>
        {isLoading && <Skeleton className="h-16 w-full" />}
        {messages && messages.length === 0 && <p className="text-sm text-slate-500">Sin mensajes enviados.</p>}
        {messages && messages.length > 0 && (
          <ul className="space-y-2">
            {messages.map((message) => (
              <li key={message.id} className="rounded-[var(--rc-radius)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow-sm)] p-3 text-sm">
                <div className="flex items-center justify-between">
                  <p className="font-medium text-slate-800">
                    {MESSAGE_CHANNEL_LABELS[message.channel]}
                    {message.subject ? ` · ${message.subject}` : ''}
                  </p>
                  <Badge tone={MESSAGE_STATUS_TONES[message.status]}>{MESSAGE_STATUS_LABELS[message.status]}</Badge>
                </div>
                <p className="mt-1 whitespace-pre-wrap text-slate-600">{message.body}</p>
                <p className="mt-1 text-xs text-slate-400">
                  {formatDateTime(message.sent_at ?? message.created_at)}
                  {message.error ? ` · Error: ${message.error}` : ''}
                </p>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
