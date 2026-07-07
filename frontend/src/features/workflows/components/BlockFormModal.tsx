import { zodResolver } from '@hookform/resolvers/zod';
import { useEffect } from 'react';
import { useForm, useWatch } from 'react-hook-form';
import { z } from 'zod';
import type { Control, UseFormRegister } from 'react-hook-form';
import type { BlockDefinition, BlockType } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { SelectField, TextAreaField, TextField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';
import { BLOCK_TYPE_LABELS, EXECUTION_MODE_LABELS } from '../../../shared/utils/labels';
import { toOptions } from '../types';
import { CONFIG_DEFAULTS, CONFIG_SCHEMAS, configToFormValues } from '../blockConfigs';
import { useActiveMessageTemplates, useActivePsychometricTests } from '../hooks/useBlockConfigOptions';

const BLOCK_TYPES = Object.keys(BLOCK_TYPE_LABELS) as [BlockType, ...BlockType[]];

const formSchema = z
  .object({
    name: z.string().trim().min(1, 'El nombre es obligatorio').max(200, 'Máximo 200 caracteres'),
    block_type: z.enum(BLOCK_TYPES, { message: 'Selecciona un tipo de bloque' }),
    execution_mode: z.enum(['automatic', 'manual']),
    config: z.record(z.string(), z.unknown()),
  })
  .superRefine((values, ctx) => {
    const configSchema = CONFIG_SCHEMAS[values.block_type as BlockType];
    if (!configSchema) return;
    const result = configSchema.safeParse(values.config);
    if (!result.success) {
      for (const issue of result.error.issues) {
        ctx.addIssue({ ...issue, path: ['config', ...issue.path] });
      }
    }
  });

type BlockFormValues = z.infer<typeof formSchema>;

function toFormValues(initial?: BlockDefinition): BlockFormValues {
  if (!initial) {
    return { name: '', block_type: '' as BlockType, execution_mode: 'automatic', config: {} };
  }
  return {
    name: initial.name,
    block_type: initial.block_type,
    execution_mode: initial.execution_mode,
    config: configToFormValues(initial.block_type, initial.config as Record<string, unknown>),
  };
}

interface BlockFormModalProps {
  open: boolean;
  onClose: () => void;
  onSave: (block: BlockDefinition) => void;
  initial?: BlockDefinition;
}

export function BlockFormModal({ open, onClose, onSave, initial }: BlockFormModalProps) {
  const {
    register,
    control,
    handleSubmit,
    setValue,
    reset,
    formState: { errors },
  } = useForm<BlockFormValues>({
    resolver: zodResolver(formSchema),
    defaultValues: toFormValues(initial),
  });

  useEffect(() => {
    // Solo re-sincroniza al abrir el modal; no en cada cambio de `initial`.
    if (open) reset(toFormValues(initial));
  }, [open]);

  const blockType = useWatch({ control, name: 'block_type' });
  const blockTypeReg = register('block_type');

  const close = () => {
    reset(toFormValues());
    onClose();
  };

  const save = handleSubmit((values) => {
    const configSchema = CONFIG_SCHEMAS[values.block_type];
    const config = configSchema.parse(values.config) as Record<string, unknown>;
    onSave({ name: values.name, block_type: values.block_type, execution_mode: values.execution_mode, config });
    reset(toFormValues());
    onClose();
  });

  const configErrors = (errors.config ?? {}) as Record<string, { message?: string } | undefined>;

  return (
    <Modal
      open={open}
      onClose={close}
      title={initial ? 'Editar bloque' : 'Agregar bloque'}
      maxWidthClassName="max-w-xl"
    >
      <form onSubmit={save} className="space-y-4" noValidate>
        <TextField label="Nombre" required error={errors.name?.message} {...register('name')} />
        <SelectField
          label="Tipo de bloque"
          required
          placeholder="Selecciona…"
          options={toOptions(BLOCK_TYPE_LABELS)}
          error={errors.block_type?.message}
          {...blockTypeReg}
          onChange={(event) => {
            blockTypeReg.onChange(event);
            const next = event.target.value as BlockType;
            if (next) setValue('config', CONFIG_DEFAULTS[next]);
          }}
        />
        <SelectField
          label="Modo de ejecución"
          options={toOptions(EXECUTION_MODE_LABELS)}
          {...register('execution_mode')}
        />

        {blockType && (
          <div className="space-y-4 rounded-md border border-slate-200 bg-slate-50 p-4">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Configuración · {BLOCK_TYPE_LABELS[blockType]}
            </p>
            <BlockConfigFields blockType={blockType} control={control} register={register} errors={configErrors} />
          </div>
        )}

        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <Button type="button" variant="secondary" onClick={close}>
            Cancelar
          </Button>
          <Button type="submit">Guardar</Button>
        </div>
      </form>
    </Modal>
  );
}

interface BlockConfigFieldsProps {
  blockType: BlockType;
  control: Control<BlockFormValues>;
  register: UseFormRegister<BlockFormValues>;
  errors: Record<string, { message?: string } | undefined>;
}

function BlockConfigFields({ blockType, control, register, errors }: BlockConfigFieldsProps) {
  const { data: templates } = useActiveMessageTemplates();
  const { data: tests } = useActivePsychometricTests();
  // Siempre se observa (reglas de hooks): solo se usa en el caso `send_message`.
  const channel = useWatch({ control, name: 'config.channel' as never }) as string | undefined;

  switch (blockType) {
    case 'cv_reception':
      return (
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input type="checkbox" {...register('config.require_cv' as const)} />
          Exigir CV para completar la recepción
        </label>
      );

    case 'ai_analysis':
      return (
        <TextField
          label="Score mínimo de match (0-100)"
          type="number"
          min={0}
          max={100}
          placeholder="Sin mínimo"
          error={errors.min_match_score?.message}
          {...register('config.min_match_score' as const)}
        />
      );

    case 'send_message': {
      const filtered = (templates ?? []).filter((template) => !channel || template.channel === channel);
      return (
        <>
          <SelectField
            label="Canal"
            options={[
              { value: 'email', label: 'Email' },
              { value: 'whatsapp', label: 'WhatsApp -- proximamente' },
              { value: 'sms', label: 'SMS -- proximamente' },
            ]}
            error={errors.channel?.message}
            {...register('config.channel' as const)}
          />
          <SelectField
            label="Plantilla"
            required
            placeholder="Selecciona…"
            options={filtered.map((template) => ({ value: template.code, label: `${template.name} (${template.code})` }))}
            error={errors.template_code?.message}
            {...register('config.template_code' as const)}
          />
        </>
      );
    }

    case 'psychometric_test':
      return (
        <>
          <SelectField
            label="Prueba psicométrica"
            placeholder="Cualquiera de la biblioteca"
            options={(tests ?? []).map((test) => ({ value: test.id, label: test.name }))}
            error={errors.test_id?.message}
            {...register('config.test_id' as const)}
          />
          <TextField
            label="Score mínimo aprobatorio (0-100)"
            type="number"
            min={0}
            max={100}
            placeholder="Sin mínimo"
            error={errors.passing_score?.message}
            {...register('config.passing_score' as const)}
          />
        </>
      );

    case 'technical_exam':
      return (
        <>
          <TextField
            label="Número de preguntas"
            type="number"
            min={5}
            max={50}
            required
            error={errors.question_count?.message}
            {...register('config.question_count' as const)}
          />
          <TextField
            label="Score mínimo aprobatorio (0-100)"
            type="number"
            min={0}
            max={100}
            placeholder="Sin mínimo"
            error={errors.passing_score?.message}
            {...register('config.passing_score' as const)}
          />
        </>
      );

    case 'interview':
      return (
        <>
          <SelectField
            label="Tipo de entrevista"
            options={[
              { value: 'hr', label: 'RH' },
              { value: 'technical', label: 'Técnica' },
            ]}
            error={errors.interview_type?.message}
            {...register('config.interview_type' as const)}
          />
          <TextField
            label="Duración (minutos)"
            type="number"
            min={15}
            max={480}
            required
            error={errors.duration_minutes?.message}
            {...register('config.duration_minutes' as const)}
          />
        </>
      );

    case 'document_request':
      return (
        <TextAreaField
          label="Documentos requeridos (separados por coma)"
          required
          rows={3}
          placeholder="INE, Comprobante de domicilio, Carta de recomendación"
          error={errors.documents?.message}
          {...register('config.documents' as const)}
        />
      );

    case 'evaluation_capture':
      return (
        <TextField
          label="Nombre del formulario"
          placeholder="Opcional"
          error={errors.form_name?.message}
          {...register('config.form_name' as const)}
        />
      );

    case 'reference_check':
      return (
        <TextField
          label="Mínimo de referencias"
          type="number"
          min={1}
          max={10}
          required
          error={errors.min_references?.message}
          {...register('config.min_references' as const)}
        />
      );

    case 'job_offer':
      return (
        <TextField
          label="La oferta expira en (días)"
          type="number"
          min={1}
          max={90}
          required
          error={errors.expires_in_days?.message}
          {...register('config.expires_in_days' as const)}
        />
      );

    case 'hiring':
      return <p className="text-sm text-slate-500">Este bloque no tiene configuración.</p>;

    case 'rejection':
      return (
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input type="checkbox" {...register('config.notify_candidate' as const)} />
          Notificar al candidato del rechazo
        </label>
      );
  }
}
