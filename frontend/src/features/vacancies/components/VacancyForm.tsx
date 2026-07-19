import { zodResolver } from '@hookform/resolvers/zod';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import type { VacancyCreate, VacancyRead } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { SelectField, TextAreaField, TextField } from '../../../shared/components/FormField';
import {
  CONTRACT_TYPE_LABELS,
  SENIORITY_LABELS,
  SOURCE_LABELS,
  WORK_MODE_LABELS,
  toOptions,
} from '../types';
import { useRecruiters } from '../hooks/useVacancies';
import { useWorkflowTemplates } from '../../workflows/hooks/useWorkflowTemplates';

const numericText = z.string().regex(/^\d*\.?\d*$/, 'Solo números');

/**
 * Espejo de `VacancyCreate` (Pydantic). Los campos numéricos y fechas se
 * capturan como string y se convierten en `toPayload` para tipado simple en RHF.
 */
const vacancySchema = z
  .object({
    title: z.string().trim().min(1, 'El título es obligatorio').max(200, 'Máximo 200 caracteres'),
    area: z.string(),
    department: z.string(),
    location: z.string(),
    description: z.string().trim().min(1, 'La descripción es obligatoria'),
    requirements: z.string(),
    salary_min: numericText,
    salary_max: numericText,
    currency: z.string().length(3, 'Código de 3 letras (ej. MXN)'),
    contract_type: z.enum(['permanent', 'temporary', 'project', 'internship'], {
      message: 'Selecciona el tipo de contratación',
    }),
    work_mode: z.enum(['onsite', 'remote', 'hybrid'], { message: 'Selecciona la modalidad' }),
    seniority: z.enum(['junior', 'mid', 'senior', 'lead'], {
      message: 'Selecciona el nivel de experiencia',
    }),
    competencies: z.string(),
    technologies: z.string(),
    positions_count: z.string().regex(/^[1-9]\d*$/, 'Debe ser un entero mayor a 0'),
    source: z.enum([
      'indeed',
      'occ',
      'computrabajo',
      'linkedin',
      'internal',
      'facebook',
      'manual',
      'public_board',
    ]),
    is_public: z.boolean(),
    opens_at: z.string(),
    closes_at: z.string(),
    assigned_recruiter_id: z.string(),
    workflow_template_id: z.string(),
  })
  .refine(
    (values) =>
      values.salary_min === '' ||
      values.salary_max === '' ||
      Number(values.salary_max) >= Number(values.salary_min),
    { message: 'El salario máximo debe ser mayor o igual al mínimo', path: ['salary_max'] },
  );

export type VacancyFormValues = z.infer<typeof vacancySchema>;

function splitList(value: string): string[] {
  return value
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean);
}

function toPayload(values: VacancyFormValues): VacancyCreate {
  return {
    title: values.title,
    area: values.area.trim() || null,
    department: values.department.trim() || null,
    location: values.location.trim() || null,
    description: values.description,
    requirements: values.requirements.trim() || null,
    salary_min: values.salary_min === '' ? null : Number(values.salary_min),
    salary_max: values.salary_max === '' ? null : Number(values.salary_max),
    currency: values.currency.toUpperCase(),
    contract_type: values.contract_type,
    work_mode: values.work_mode,
    seniority: values.seniority,
    competencies: splitList(values.competencies),
    technologies: splitList(values.technologies),
    positions_count: Number(values.positions_count),
    source: values.source,
    is_public: values.is_public,
    opens_at: values.opens_at ? `${values.opens_at}T00:00:00` : null,
    closes_at: values.closes_at ? `${values.closes_at}T00:00:00` : null,
    assigned_recruiter_id: values.assigned_recruiter_id || null,
    workflow_template_id: values.workflow_template_id || null,
  };
}

function toFormValues(vacancy?: VacancyRead): VacancyFormValues {
  return {
    title: vacancy?.title ?? '',
    area: vacancy?.area ?? '',
    department: vacancy?.department ?? '',
    location: vacancy?.location ?? '',
    description: vacancy?.description ?? '',
    requirements: vacancy?.requirements ?? '',
    salary_min: vacancy?.salary_min != null ? String(vacancy.salary_min) : '',
    salary_max: vacancy?.salary_max != null ? String(vacancy.salary_max) : '',
    currency: vacancy?.currency ?? 'MXN',
    contract_type: vacancy?.contract_type ?? ('' as VacancyFormValues['contract_type']),
    work_mode: vacancy?.work_mode ?? ('' as VacancyFormValues['work_mode']),
    seniority: vacancy?.seniority ?? ('' as VacancyFormValues['seniority']),
    competencies: (vacancy?.competencies ?? []).join(', '),
    technologies: (vacancy?.technologies ?? []).join(', '),
    positions_count: String(vacancy?.positions_count ?? 1),
    source: vacancy?.source ?? 'manual',
    is_public: vacancy?.is_public ?? false,
    opens_at: vacancy?.opens_at ? vacancy.opens_at.slice(0, 10) : '',
    closes_at: vacancy?.closes_at ? vacancy.closes_at.slice(0, 10) : '',
    assigned_recruiter_id: vacancy?.assigned_recruiter_id ?? '',
    workflow_template_id: vacancy?.workflow_template_id ?? '',
  };
}

interface VacancyFormProps {
  /** Vacante existente para edición; omitir para creación. */
  vacancy?: VacancyRead;
  onSubmit: (payload: VacancyCreate) => void;
  submitting: boolean;
  onCancel: () => void;
}

export function VacancyForm({ vacancy, onSubmit, submitting, onCancel }: VacancyFormProps) {
  const { data: recruiters } = useRecruiters();
  const { data: templates } = useWorkflowTemplates({ page: 1, size: 100, status: 'published' });
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<VacancyFormValues>({
    resolver: zodResolver(vacancySchema),
    defaultValues: toFormValues(vacancy),
  });

  return (
    <form
      onSubmit={handleSubmit((values) => onSubmit(toPayload(values)))}
      className="space-y-5 rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-6"
      noValidate
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <TextField
            label="Título de la vacante"
            required
            placeholder="Ej. Desarrollador Backend Sr."
            error={errors.title?.message}
            {...register('title')}
          />
        </div>
        <TextField label="Área" placeholder="Ej. Tecnología" error={errors.area?.message} {...register('area')} />
        <TextField
          label="Departamento"
          placeholder="Ej. Ingeniería de Software"
          error={errors.department?.message}
          {...register('department')}
        />
        <TextField
          label="Ubicación"
          placeholder="Ej. Ciudad de México"
          error={errors.location?.message}
          {...register('location')}
        />
      </div>

      <TextAreaField
        label="Descripción"
        required
        rows={5}
        placeholder="Responsabilidades, objetivos del puesto…"
        error={errors.description?.message}
        {...register('description')}
      />
      <TextAreaField
        label="Requisitos"
        rows={4}
        placeholder="Escolaridad, años de experiencia, certificaciones…"
        error={errors.requirements?.message}
        {...register('requirements')}
      />

      <div className="grid gap-4 sm:grid-cols-3">
        <TextField
          label="Salario mínimo"
          type="number"
          step="0.01"
          min={0}
          inputMode="decimal"
          placeholder="0"
          error={errors.salary_min?.message}
          {...register('salary_min')}
        />
        <TextField
          label="Salario máximo"
          type="number"
          step="0.01"
          min={0}
          inputMode="decimal"
          placeholder="0"
          error={errors.salary_max?.message}
          {...register('salary_max')}
        />
        <TextField label="Moneda" error={errors.currency?.message} {...register('currency')} />
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <SelectField
          label="Tipo de contratación"
          required
          placeholder="Selecciona…"
          options={toOptions(CONTRACT_TYPE_LABELS)}
          error={errors.contract_type?.message}
          {...register('contract_type')}
        />
        <SelectField
          label="Modalidad"
          required
          placeholder="Selecciona…"
          options={toOptions(WORK_MODE_LABELS)}
          error={errors.work_mode?.message}
          {...register('work_mode')}
        />
        <SelectField
          label="Nivel de experiencia"
          required
          placeholder="Selecciona…"
          options={toOptions(SENIORITY_LABELS)}
          error={errors.seniority?.message}
          {...register('seniority')}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label="Competencias (separadas por coma)"
          placeholder="Liderazgo, Comunicación, Análisis"
          error={errors.competencies?.message}
          {...register('competencies')}
        />
        <TextField
          label="Tecnologías (separadas por coma)"
          placeholder="Python, PostgreSQL, Docker"
          error={errors.technologies?.message}
          {...register('technologies')}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-4">
        <TextField
          label="Núm. de posiciones"
          type="number"
          min={1}
          step={1}
          inputMode="numeric"
          error={errors.positions_count?.message}
          {...register('positions_count')}
        />
        <SelectField
          label="Origen"
          options={toOptions(SOURCE_LABELS)}
          error={errors.source?.message}
          {...register('source')}
        />
        <TextField label="Fecha de apertura" type="date" error={errors.opens_at?.message} {...register('opens_at')} />
        <TextField label="Fecha de cierre" type="date" error={errors.closes_at?.message} {...register('closes_at')} />
      </div>

      <label className="flex items-start gap-2 text-sm">
        <input
          type="checkbox"
          className="mt-0.5 h-4 w-4 rounded border-slate-300 text-[var(--rc-accent)] focus:ring-[var(--rc-accent)]"
          {...register('is_public')}
        />
        <span>
          <span className="font-medium text-[var(--rc-subtitle-color)]">
            Publicar en la bolsa de trabajo pública
          </span>
          <span className="block text-xs text-slate-500">
            Aparecerá en /empleos sin necesidad de cuenta, siempre que la vacante esté{' '}
            <strong>abierta</strong> y tu empresa acepte postulaciones públicas (ver Configuración
            → Perfil público).
          </span>
        </span>
      </label>

      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField
          label="Reclutador asignado"
          placeholder="Sin asignar"
          options={(recruiters ?? []).map((user) => ({ value: user.id, label: user.full_name }))}
          error={errors.assigned_recruiter_id?.message}
          {...register('assigned_recruiter_id')}
        />
        <SelectField
          label="Workflow asignado"
          placeholder="Sin workflow"
          options={(templates?.items ?? []).map((template) => ({ value: template.id, label: template.name }))}
          error={errors.workflow_template_id?.message}
          {...register('workflow_template_id')}
        />
      </div>

      <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
        <Button type="button" variant="secondary" onClick={onCancel}>
          Cancelar
        </Button>
        <Button type="submit" loading={submitting}>
          {vacancy ? 'Guardar cambios' : 'Crear vacante'}
        </Button>
      </div>
    </form>
  );
}
