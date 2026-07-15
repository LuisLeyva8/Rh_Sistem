import { zodResolver } from '@hookform/resolvers/zod';
import { Plus, Trash2 } from 'lucide-react';
import { useFieldArray, useForm } from 'react-hook-form';
import { z } from 'zod';
import type { TestCreate, TestDetailRead } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { TextAreaField, TextField } from '../../../shared/components/FormField';
import { toQuestions } from '../types';

const optionSchema = z.object({
  label: z.string().trim().min(1, 'Opción vacía').max(500, 'Máximo 500 caracteres'),
  score: z
    .string()
    .regex(/^\d{1,3}(\.\d{1,2})?$/, 'Score inválido (0-100)')
    .refine((v) => Number(v) <= 100, 'Score inválido (0-100)'),
});

const questionSchema = z.object({
  text: z.string().trim().min(1, 'La pregunta es obligatoria').max(2000, 'Máximo 2000 caracteres'),
  options: z.array(optionSchema).min(2, 'Agrega al menos 2 opciones').max(10, 'Máximo 10 opciones'),
});

const schema = z
  .object({
    name: z.string().trim().min(1, 'El nombre es obligatorio').max(200, 'Máximo 200 caracteres'),
    description: z.string().max(2000, 'Máximo 2000 caracteres'),
    instructions: z.string().max(5000, 'Máximo 5000 caracteres'),
    time_limit_minutes: z
      .string()
      .regex(/^\d*$/, 'Solo números')
      .refine((v) => v === '' || (Number(v) >= 5 && Number(v) <= 480), 'Debe estar entre 5 y 480 minutos'),
    questions: z.array(questionSchema).min(1, 'Agrega al menos una pregunta').max(200, 'Máximo 200 preguntas'),
  })
  .refine((values) => values.questions.some((q) => q.options.some((o) => Number(o.score) > 0)), {
    message: 'Al menos una opción debe tener un puntaje mayor a 0',
    path: ['questions'],
  });

export type TestFormValues = z.infer<typeof schema>;

function toPayload(values: TestFormValues): TestCreate {
  return {
    name: values.name,
    description: values.description.trim() || null,
    instructions: values.instructions.trim() || null,
    time_limit_minutes: values.time_limit_minutes ? Number(values.time_limit_minutes) : null,
    questions: values.questions.map((q, qIndex) => ({
      id: qIndex + 1,
      text: q.text,
      options: q.options.map((o, oIndex) => ({
        value: `opt_${qIndex + 1}_${oIndex + 1}`,
        label: o.label,
        score: Number(o.score),
      })),
    })),
  };
}

function toFormValues(test?: TestDetailRead): TestFormValues {
  const questions = test ? toQuestions(test.questions) : [];
  return {
    name: test?.name ?? '',
    description: test?.description ?? '',
    instructions: test?.instructions ?? '',
    time_limit_minutes: test?.time_limit_minutes != null ? String(test.time_limit_minutes) : '',
    questions: questions.length
      ? questions.map((q) => ({
          text: q.text,
          options: q.options.map((o) => ({ label: o.label, score: String(o.score) })),
        }))
      : [
          {
            text: '',
            options: [
              { label: '', score: '0' },
              { label: '', score: '0' },
            ],
          },
        ],
  };
}

function QuestionOptions({ questionIndex, control, register, errors }: {
  questionIndex: number;
  control: ReturnType<typeof useForm<TestFormValues>>['control'];
  register: ReturnType<typeof useForm<TestFormValues>>['register'];
  errors: ReturnType<typeof useForm<TestFormValues>>['formState']['errors'];
}) {
  const { fields, append, remove } = useFieldArray({ control, name: `questions.${questionIndex}.options` });

  return (
    <div className="space-y-2">
      {fields.map((field, optionIndex) => (
        <div key={field.id} className="flex items-start gap-2">
          <div className="flex-1">
            <TextField
              label={`Opción ${optionIndex + 1}`}
              maxLength={500}
              error={errors.questions?.[questionIndex]?.options?.[optionIndex]?.label?.message}
              {...register(`questions.${questionIndex}.options.${optionIndex}.label`)}
            />
          </div>
          <div className="w-24">
            <TextField
              label="Puntaje"
              type="number"
              step="0.01"
              min={0}
              max={100}
              inputMode="decimal"
              error={errors.questions?.[questionIndex]?.options?.[optionIndex]?.score?.message}
              {...register(`questions.${questionIndex}.options.${optionIndex}.score`)}
            />
          </div>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className="mt-6"
            disabled={fields.length <= 2}
            onClick={() => remove(optionIndex)}
          >
            <Trash2 className="h-4 w-4 text-red-500" aria-hidden />
          </Button>
        </div>
      ))}
      <Button type="button" variant="secondary" size="sm" onClick={() => append({ label: '', score: '0' })}>
        <Plus className="h-4 w-4" aria-hidden />
        Agregar opción
      </Button>
    </div>
  );
}

interface TestFormProps {
  test?: TestDetailRead;
  onSubmit: (payload: TestCreate) => void;
  submitting: boolean;
  onCancel: () => void;
}

export function TestForm({ test, onSubmit, submitting, onCancel }: TestFormProps) {
  const {
    register,
    control,
    handleSubmit,
    formState: { errors },
  } = useForm<TestFormValues>({
    resolver: zodResolver(schema),
    defaultValues: toFormValues(test),
  });
  const { fields, append, remove } = useFieldArray({ control, name: 'questions' });

  return (
    <form
      onSubmit={handleSubmit((values) => onSubmit(toPayload(values)))}
      className="space-y-5 rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-6"
      noValidate
    >
      <TextField
        label="Nombre de la prueba"
        required
        maxLength={200}
        error={errors.name?.message}
        {...register('name')}
      />
      <TextAreaField
        label="Descripción"
        rows={2}
        maxLength={2000}
        error={errors.description?.message}
        {...register('description')}
      />
      <TextAreaField
        label="Instrucciones para el candidato"
        rows={2}
        maxLength={5000}
        error={errors.instructions?.message}
        {...register('instructions')}
      />
      <TextField
        label="Límite de tiempo (minutos)"
        type="number"
        min={5}
        max={480}
        step={1}
        inputMode="numeric"
        placeholder="Sin límite"
        error={errors.time_limit_minutes?.message}
        {...register('time_limit_minutes')}
      />

      <div className="space-y-4 border-t border-slate-100 pt-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-700">Preguntas</h3>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() =>
            append({
              text: '',
              options: [
                { label: '', score: '0' },
                { label: '', score: '0' },
              ],
            })
          }
          >
            <Plus className="h-4 w-4" aria-hidden />
            Agregar pregunta
          </Button>
        </div>
        {errors.questions?.root?.message && <p className="text-xs text-red-600">{errors.questions.root.message}</p>}

        {fields.map((field, index) => (
          <div key={field.id} className="space-y-3 rounded-md border border-slate-200 p-4">
            <div className="flex items-start justify-between gap-2">
              <div className="flex-1 space-y-3">
                <TextAreaField
                  label={`Pregunta ${index + 1}`}
                  rows={2}
                  maxLength={2000}
                  error={errors.questions?.[index]?.text?.message}
                  {...register(`questions.${index}.text`)}
                />
              </div>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={fields.length <= 1}
                onClick={() => remove(index)}
              >
                <Trash2 className="h-4 w-4 text-red-500" aria-hidden />
              </Button>
            </div>
            {errors.questions?.[index]?.options?.message && (
              <p className="text-xs text-red-600">{errors.questions[index]?.options?.message}</p>
            )}
            <QuestionOptions questionIndex={index} control={control} register={register} errors={errors} />
          </div>
        ))}
      </div>

      <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
        <Button type="button" variant="secondary" onClick={onCancel}>
          Cancelar
        </Button>
        <Button type="submit" loading={submitting}>
          {test ? 'Guardar cambios' : 'Crear prueba'}
        </Button>
      </div>
    </form>
  );
}
