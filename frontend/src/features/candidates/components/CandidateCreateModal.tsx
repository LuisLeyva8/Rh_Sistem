import { zodResolver } from '@hookform/resolvers/zod';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import type { CandidateCreate } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { SelectField, TextField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';
import { useVacancies } from '../../vacancies/hooks/useVacancies';

const schema = z.object({
  vacancy_id: z.string().min(1, 'Selecciona una vacante'),
  full_name: z.string().trim().min(1, 'El nombre es obligatorio'),
  email: z.string().trim().email('Correo inválido'),
  phone: z.string(),
  whatsapp: z.string(),
});

type FormValues = z.infer<typeof schema>;

function toPayload(values: FormValues): CandidateCreate {
  return {
    vacancy_id: values.vacancy_id,
    full_name: values.full_name,
    email: values.email,
    phone: values.phone.trim() || null,
    whatsapp: values.whatsapp.trim() || null,
    source: 'manual',
  };
}

interface CandidateCreateModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (payload: CandidateCreate) => void;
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
  const { data: vacancies } = useVacancies({ page: 1, size: 100, status: 'open' });
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { vacancy_id: defaultVacancyId ?? '', full_name: '', email: '', phone: '', whatsapp: '' },
  });

  const close = () => {
    reset();
    onClose();
  };

  return (
    <Modal open={open} onClose={close} title="Nuevo candidato">
      <form
        onSubmit={handleSubmit((values) => onSubmit(toPayload(values)))}
        className="space-y-4"
        noValidate
      >
        <SelectField
          label="Vacante"
          required
          placeholder="Selecciona…"
          options={(vacancies?.items ?? []).map((v) => ({ value: v.id, label: v.title }))}
          error={errors.vacancy_id?.message}
          {...register('vacancy_id')}
        />
        <TextField label="Nombre completo" required error={errors.full_name?.message} {...register('full_name')} />
        <TextField label="Correo" type="email" required error={errors.email?.message} {...register('email')} />
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label="Teléfono" error={errors.phone?.message} {...register('phone')} />
          <TextField label="WhatsApp" error={errors.whatsapp?.message} {...register('whatsapp')} />
        </div>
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
