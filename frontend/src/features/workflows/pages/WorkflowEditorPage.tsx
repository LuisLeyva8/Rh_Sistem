import { ArrowLeft, ArrowDown, ArrowUp, Pencil, Plus, Trash2 } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { apiErrorMessage } from '../../../api/client';
import type { BlockDefinition } from '../../../api/types';
import { Badge } from '../../../shared/components/Badge';
import { Button } from '../../../shared/components/Button';
import { EmptyState } from '../../../shared/components/EmptyState';
import { ConfirmDialog } from '../../../shared/components/Modal';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Skeleton } from '../../../shared/components/Skeleton';
import { useToast } from '../../../shared/components/Toast';
import { BLOCK_TYPE_LABELS, EXECUTION_MODE_LABELS, WORKFLOW_TEMPLATE_STATUS_LABELS } from '../../../shared/utils/labels';
import { BlockFormModal } from '../components/BlockFormModal';
import {
  useArchiveTemplate,
  useDeleteDraftTemplate,
  useNewTemplateVersion,
  usePublishTemplate,
  useReplaceBlocks,
  useWorkflowTemplate,
} from '../hooks/useWorkflowTemplates';
import { WORKFLOW_TEMPLATE_STATUS_TONES } from '../types';

interface EditorBlock extends BlockDefinition {
  key: string;
}

export function WorkflowEditorPage() {
  const { templateId = '' } = useParams();
  const navigate = useNavigate();
  const { toast } = useToast();
  const tempCounter = useRef(0);

  const { data: template, isLoading, isError } = useWorkflowTemplate(templateId);
  const replaceBlocks = useReplaceBlocks(templateId);
  const publish = usePublishTemplate(templateId);
  const archive = useArchiveTemplate(templateId);
  const newVersion = useNewTemplateVersion(templateId);
  const deleteDraft = useDeleteDraftTemplate();

  const [blocks, setBlocks] = useState<EditorBlock[]>([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingIndex, setEditingIndex] = useState<number | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    if (template) {
      setBlocks(
        template.blocks.map((b) => ({
          key: b.id,
          name: b.name,
          block_type: b.block_type,
          execution_mode: b.execution_mode,
          config: b.config,
        })),
      );
    }
    // Solo re-sincroniza al cambiar de plantilla; el guardado local actualiza el estado directo.
  }, [template?.id]);

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-1/3" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (isError || !template) {
    return (
      <EmptyState
        title="Plantilla no encontrada"
        description="Puede que haya sido eliminada o que no tengas acceso a ella."
        action={
          <Link to="/workflows">
            <Button variant="secondary">Volver al listado</Button>
          </Link>
        }
      />
    );
  }

  const isDraft = template.status === 'draft';

  const move = (index: number, delta: number) => {
    const target = index + delta;
    if (target < 0 || target >= blocks.length) return;
    setBlocks((current) => {
      const next = [...current];
      const [moved] = next.splice(index, 1);
      if (!moved) return current;
      next.splice(target, 0, moved);
      return next;
    });
  };

  const save = () => {
    replaceBlocks.mutate(
      blocks.map((b) => ({ name: b.name, block_type: b.block_type, execution_mode: b.execution_mode, config: b.config })),
      {
        onSuccess: (data) => {
          setBlocks(
            data.map((b) => ({
              key: b.id,
              name: b.name,
              block_type: b.block_type,
              execution_mode: b.execution_mode,
              config: b.config,
            })),
          );
          toast('success', 'Bloques guardados');
        },
        onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo guardar la plantilla')),
      },
    );
  };

  return (
    <div>
      <Link to="/workflows" className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700">
        <ArrowLeft className="h-4 w-4" aria-hidden />
        Workflows
      </Link>

      <PageHeader
        title={`${template.name} · v${template.version}`}
        description={template.description ?? undefined}
        actions={
          <>
            <Badge tone={WORKFLOW_TEMPLATE_STATUS_TONES[template.status]}>
              {WORKFLOW_TEMPLATE_STATUS_LABELS[template.status]}
            </Badge>
            {isDraft && (
              <>
                <Button variant="danger" onClick={() => setConfirmDelete(true)}>
                  Eliminar borrador
                </Button>
                <Button
                  variant="secondary"
                  loading={publish.isPending}
                  disabled={blocks.length === 0}
                  onClick={() =>
                    publish.mutate(undefined, {
                      onSuccess: () => toast('success', 'Plantilla publicada'),
                      onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo publicar')),
                    })
                  }
                >
                  Publicar
                </Button>
              </>
            )}
            {template.status === 'published' && (
              <Button
                variant="secondary"
                loading={archive.isPending}
                onClick={() =>
                  archive.mutate(undefined, {
                    onSuccess: () => toast('success', 'Plantilla archivada'),
                    onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo archivar')),
                  })
                }
              >
                Archivar
              </Button>
            )}
            {template.status !== 'draft' && (
              <Button
                loading={newVersion.isPending}
                onClick={() =>
                  newVersion.mutate(undefined, {
                    onSuccess: (data) => {
                      toast('success', 'Nueva versión creada como borrador');
                      navigate(`/workflows/${data.id}`);
                    },
                    onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo crear una nueva versión')),
                  })
                }
              >
                Nueva versión
              </Button>
            )}
          </>
        }
      />

      <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
        <div className="mb-3 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-700">Bloques del workflow</h3>
          {isDraft && (
            <div className="flex gap-2">
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  setEditingIndex(null);
                  setModalOpen(true);
                }}
              >
                <Plus className="h-4 w-4" aria-hidden />
                Agregar bloque
              </Button>
              <Button size="sm" loading={replaceBlocks.isPending} onClick={save}>
                Guardar cambios
              </Button>
            </div>
          )}
        </div>

        {blocks.length === 0 && (
          <p className="text-sm text-slate-500">
            {isDraft ? 'Agrega bloques para armar el flujo.' : 'Esta plantilla no tiene bloques.'}
          </p>
        )}

        {blocks.length > 0 && (
          <ol className="space-y-2">
            {blocks.map((block, index) => (
              <li
                key={block.key}
                className="flex items-center justify-between rounded-[var(--rc-radius)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow-sm)] p-3 text-sm"
              >
                <div>
                  <p className="font-medium text-slate-800">
                    {index + 1}. {block.name}
                  </p>
                  <p className="text-xs text-slate-500">
                    {BLOCK_TYPE_LABELS[block.block_type]} · {EXECUTION_MODE_LABELS[block.execution_mode]}
                  </p>
                </div>
                {isDraft && (
                  <div className="flex items-center gap-1">
                    <Button size="sm" variant="ghost" disabled={index === 0} onClick={() => move(index, -1)}>
                      <ArrowUp className="h-4 w-4" aria-hidden />
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      disabled={index === blocks.length - 1}
                      onClick={() => move(index, 1)}
                    >
                      <ArrowDown className="h-4 w-4" aria-hidden />
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => {
                        setEditingIndex(index);
                        setModalOpen(true);
                      }}
                    >
                      <Pencil className="h-4 w-4" aria-hidden />
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => setBlocks((current) => current.filter((_, i) => i !== index))}
                    >
                      <Trash2 className="h-4 w-4 text-red-500" aria-hidden />
                    </Button>
                  </div>
                )}
              </li>
            ))}
          </ol>
        )}
      </section>

      <BlockFormModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        initial={editingIndex != null ? blocks[editingIndex] : undefined}
        onSave={(def) => {
          if (editingIndex != null) {
            setBlocks((current) => current.map((b, i) => (i === editingIndex ? { ...def, key: b.key } : b)));
          } else {
            setBlocks((current) => [...current, { ...def, key: `new-${tempCounter.current++}` }]);
          }
        }}
      />

      <ConfirmDialog
        open={confirmDelete}
        onClose={() => setConfirmDelete(false)}
        onConfirm={() =>
          deleteDraft.mutate(templateId, {
            onSuccess: () => {
              toast('success', 'Borrador eliminado');
              navigate('/workflows');
            },
            onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo eliminar el borrador')),
          })
        }
        title="Eliminar borrador"
        message={`Se eliminará la plantilla "${template.name}" (v${template.version}). Esta acción no se puede deshacer.`}
        confirmLabel="Eliminar"
        destructive
        loading={deleteDraft.isPending}
      />
    </div>
  );
}
