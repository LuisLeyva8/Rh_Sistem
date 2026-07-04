import { useState } from 'react';
import type { WorkflowTemplateCreate } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { TextAreaField, TextField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';

interface TemplateCreateModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (payload: WorkflowTemplateCreate) => void;
  submitting: boolean;
}

export function TemplateCreateModal({ open, onClose, onSubmit, submitting }: TemplateCreateModalProps) {
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');

  const close = () => {
    setName('');
    setDescription('');
    onClose();
  };

  return (
    <Modal open={open} onClose={close} title="Nueva plantilla de workflow">
      <div className="space-y-4">
        <TextField label="Nombre" required value={name} onChange={(event) => setName(event.target.value)} />
        <TextAreaField
          label="Descripción"
          rows={3}
          value={description}
          onChange={(event) => setDescription(event.target.value)}
        />
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <Button type="button" variant="secondary" onClick={close}>
            Cancelar
          </Button>
          <Button
            type="button"
            disabled={!name.trim()}
            loading={submitting}
            onClick={() => onSubmit({ name: name.trim(), description: description.trim() || null })}
          >
            Crear
          </Button>
        </div>
      </div>
    </Modal>
  );
}
