import { zodResolver } from '@hookform/resolvers/zod';
import { useEffect, useState } from 'react';
import { Controller, useForm } from 'react-hook-form';
import { z } from 'zod';
import type { CandidateCreate } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { SelectField, TextField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';
import { PhoneField } from '../../../shared/components/PhoneField';
import { useVacancies } from '../../vacancies/hooks/useVacancies';

const CV_ACCEPT = 'application/pdf,.doc,.docx,image/jpeg,image/png';

const schema = z.object({
  vacancy_id: z.string().min(1, 'Selecciona una vacante'),
  full_name: z.string().trim().min(1, 'El nombre es obligatorio').max(200, 'Máximo 200 caracteres'),
  email: z.string().trim().email('Correo inválido'),
  phone: z.string().regex(/^$|^\+\d{1,3} \d{1,10}$/, 'Teléfono inválido'),
  notify_candidate: z.boolean(),
});

type FormValues = z.infer<typeof schema>;

function toPayload(values: FormValues): CandidateCreate {
  return {
    vacancy_id: values.vacancy_id,
    full_name: values.full_name,
    email: values.email,
    phone: values.phone.trim() || null,
    source: 'manual',
    notify_candidate: values.notify_candidate,
  };
}

interface CandidateCreateModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (payload: CandidateCreate, cvFile: File | null) => void;
  submitting: boolean;
  defaultVacancyId?: string;
}

export function CandidateCreateModal({
  open,
  onClose,
  onSubmit,
  submitting,
  defaultVacancyId,
}: CandidateCreateModalProps) {
  const { data: vacancies } = useVacancies({ page: 1, size: 100 });
  const assignableVacancies = (vacancies?.items ?? []).filter(
    (v) => v.status !== 'closed' && v.status !== 'cancelled',
  );
  const [cvFile, setCvFile] = useState<File | null>(null);
  const {
    register,
    control,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { vacancy_id: defaultVacancyId ?? '', full_name: '', email: '', phone: '', notify_candidate: false },
  });

  useEffect(() => {
    if (open) {
      reset({ vacancy_id: defaultVacancyId ?? '', full_name: '', email: '', phone: '', notify_candidate: false });
    }
  }, [open, defaultVacancyId, reset]);

  const close = () => {
    reset();
    setCvFile(null);
    onClose();
  };

  return (
    <Modal open={open} onClose={close} title="Nuevo candidato">
      <form onSubmit={handleSubmit((values) => onSubmit(toPayload(values), cvFile))} className="space-y-4" noValidate>
        <SelectField
          label="Vacante"
          required
          placeholder="Selecciona…"
          options={assignableVacancies.map((v) => ({ value: v.id, label: v.title }))}
          error={errors.vacancy_id?.message}
          {...register('vacancy_id')}
        />
        <TextField
          label="Nombre completo"
          required
          maxLength={200}
          error={errors.full_name?.message}
          {...register('full_name')}
        />
        <TextField label="Correo" type="email" required error={errors.email?.message} {...register('email')} />
        <Controller
          control={control}
          name="phone"
          render={({ field }) => <PhoneField value={field.value} onChange={field.onChange} error={errors.phone?.message} />}
        />
        <div>
          <label className="mb-1 block text-sm font-medium text-slate-700">CV (PDF de preferencia)</label>
          <input
            type="file"
            accept={CV_ACCEPT}
            onChange={(event) => setCvFile(event.target.files?.[0] ?? null)}
            className="block w-full text-sm text-slate-600 file:mr-3 file:rounded-md file:border-0 file:bg-indigo-50 file:px-3 file:py-2 file:text-sm file:font-medium file:text-indigo-700 hover:file:bg-indigo-100"
          />
        </div>
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input type="checkbox" {...register('notify_candidate')} />
          Notificar al candidato por correo (acuse de postulación)
        </label>
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <Button type="button" variant="secondary" onClick={close}>
            Cancelar
          </Button>
          <Button type="submit" loading={submitting}>
            Crear candidato
          </Button>
        </div>
      </form>
    </Modal>
  );
}
