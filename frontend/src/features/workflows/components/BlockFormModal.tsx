import { useState } from 'react';
import type { BlockDefinition, BlockType, ExecutionMode } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { SelectField, TextAreaField, TextField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';
import { BLOCK_TYPE_LABELS, EXECUTION_MODE_LABELS } from '../../../shared/utils/labels';
import { toOptions } from '../types';

interface BlockFormModalProps {
  open: boolean;
  onClose: () => void;
  onSave: (block: BlockDefinition) => void;
  initial?: BlockDefinition;
}

/**
 * Config se edita como JSON crudo: cada `block_type` tiene su propio schema Pydantic
 * en el backend (validado al guardar los bloques); replicar los 12 formularios
 * específicos queda como mejora futura.
 */
export function BlockFormModal({ open, onClose, onSave, initial }: BlockFormModalProps) {
  const [name, setName] = useState(initial?.name ?? '');
  const [blockType, setBlockType] = useState<BlockType | ''>(initial?.block_type ?? '');
  const [executionMode, setExecutionMode] = useState<ExecutionMode>(initial?.execution_mode ?? 'automatic');
  const [configText, setConfigText] = useState(JSON.stringify(initial?.config ?? {}, null, 2));
  const [configError, setConfigError] = useState('');

  const reset = () => {
    setName('');
    setBlockType('');
    setExecutionMode('automatic');
    setConfigText('{}');
    setConfigError('');
  };

  const close = () => {
    reset();
    onClose();
  };

  const save = () => {
    if (!name.trim() || !blockType) return;
    let config: Record<string, unknown>;
    try {
      config = configText.trim() ? JSON.parse(configText) : {};
    } catch {
      setConfigError('JSON inválido');
      return;
    }
    setConfigError('');
    onSave({ name: name.trim(), block_type: blockType, execution_mode: executionMode, config });
    reset();
    onClose();
  };

  return (
    <Modal open={open} onClose={close} title={initial ? 'Editar bloque' : 'Agregar bloque'}>
      <div className="space-y-4">
        <TextField label="Nombre" required value={name} onChange={(event) => setName(event.target.value)} />
        <SelectField
          label="Tipo de bloque"
          required
          placeholder="Selecciona…"
          options={toOptions(BLOCK_TYPE_LABELS)}
          value={blockType}
          onChange={(event) => setBlockType(event.target.value as BlockType)}
        />
        <SelectField
          label="Modo de ejecución"
          options={toOptions(EXECUTION_MODE_LABELS)}
          value={executionMode}
          onChange={(event) => setExecutionMode(event.target.value as ExecutionMode)}
        />
        <TextAreaField
          label="Configuración (JSON)"
          rows={5}
          value={configText}
          onChange={(event) => setConfigText(event.target.value)}
          error={configError}
        />
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <Button type="button" variant="secondary" onClick={close}>
            Cancelar
          </Button>
          <Button type="button" disabled={!name.trim() || !blockType} onClick={save}>
            Guardar
          </Button>
        </div>
      </div>
    </Modal>
  );
}
