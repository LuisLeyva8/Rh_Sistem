import { Pencil, Plus } from 'lucide-react';
import { useState } from 'react';
import { apiErrorMessage } from '../../../api/client';
import type { MessageTemplateRead } from '../../../api/types';
import { Badge } from '../../../shared/components/Badge';
import { Button } from '../../../shared/components/Button';
import { EmptyState } from '../../../shared/components/EmptyState';
import { PageHeader } from '../../../shared/components/PageHeader';
import { TableSkeleton } from '../../../shared/components/Skeleton';
import { Table, type Column } from '../../../shared/components/Table';
import { useToast } from '../../../shared/components/Toast';
import { MESSAGE_CHANNEL_LABELS } from '../../candidates/types';
import { TemplateFormModal } from '../components/TemplateFormModal';
import { useCreateMessageTemplate, useMessageTemplates, useUpdateMessageTemplate } from '../hooks/useMessageTemplates';

function ActivateButton({ template }: { template: MessageTemplateRead }) {
  const update = useUpdateMessageTemplate(template.id);
  const { toast } = useToast();
  return (
    <Button
      size="sm"
      variant="ghost"
      loading={update.isPending}
      onClick={() =>
        update.mutate(
          { is_active: !template.is_active },
          {
            onSuccess: () => toast('success', template.is_active ? 'Plantilla desactivada' : 'Plantilla activada'),
            onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo cambiar el estado')),
          },
        )
      }
    >
      {template.is_active ? 'Desactivar' : 'Activar'}
    </Button>
  );
}

export function MessageTemplateListPage() {
  const { data: templates, isLoading, isError } = useMessageTemplates();
  const createTemplate = useCreateMessageTemplate();
  const { toast } = useToast();
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<MessageTemplateRead | undefined>(undefined);
  const updateTemplate = useUpdateMessageTemplate(editing?.id ?? '');

  const columns: Column<MessageTemplateRead>[] = [
    {
      header: 'Plantilla',
      cell: (t) => (
        <div>
          <p className="font-medium text-slate-800">{t.name}</p>
          <p className="text-xs text-slate-500">{t.code}</p>
        </div>
      ),
    },
    { header: 'Canal', cell: (t) => MESSAGE_CHANNEL_LABELS[t.channel] },
    { header: 'Estado', cell: (t) => <Badge tone={t.is_active ? 'green' : 'slate'}>{t.is_active ? 'Activa' : 'Inactiva'}</Badge> },
    {
      header: '',
      cell: (t) => (
        <div className="flex items-center justify-end gap-1">
          <ActivateButton template={t} />
          <Button
            size="sm"
            variant="ghost"
            onClick={() => {
              setEditing(t);
              setModalOpen(true);
            }}
          >
            <Pencil className="h-4 w-4" aria-hidden />
          </Button>
        </div>
      ),
      className: 'text-right',
    },
  ];

  return (
    <div>
      <PageHeader
        title="Mensajería"
        description="Plantillas de mensajes usadas por workflows, reglas y envíos manuales"
        actions={
          <Button
            onClick={() => {
              setEditing(undefined);
              setModalOpen(true);
            }}
          >
            <Plus className="h-4 w-4" aria-hidden />
            Nueva plantilla
          </Button>
        }
      />

      {isLoading && <TableSkeleton cols={4} />}
      {isError && <EmptyState title="No se pudieron cargar las plantillas" description="Intenta de nuevo en unos momentos." />}
      {templates && templates.length === 0 && (
        <EmptyState
          title="Sin plantillas"
          description="Crea tu primera plantilla de mensaje."
          action={
            <Button onClick={() => setModalOpen(true)}>
              <Plus className="h-4 w-4" aria-hidden />
              Nueva plantilla
            </Button>
          }
        />
      )}
      {templates && templates.length > 0 && <Table columns={columns} rows={templates} rowKey={(t) => t.id} />}

      <TemplateFormModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        template={editing}
        submitting={createTemplate.isPending || updateTemplate.isPending}
        onSubmit={(payload) => {
          if (editing) {
            updateTemplate.mutate(
              { name: payload.name, channel: payload.channel, subject: payload.subject, body: payload.body, design: payload.design },
              {
                onSuccess: () => {
                  toast('success', 'Plantilla actualizada');
                  setModalOpen(false);
                },
                onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo actualizar la plantilla')),
              },
            );
          } else {
            createTemplate.mutate(payload, {
              onSuccess: () => {
                toast('success', 'Plantilla creada');
                setModalOpen(false);
              },
              onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo crear la plantilla')),
            });
          }
        }}
      />
    </div>
  );
}
