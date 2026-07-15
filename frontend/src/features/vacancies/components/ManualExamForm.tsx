import { zodResolver } from '@hookform/resolvers/zod';
import { Plus, Trash2 } from 'lucide-react';
import { useFieldArray, useForm } from 'react-hook-form';
import { z } from 'zod';
import type { ExamDetailRead, ManualExamCreate } from '../../../api/types';
import { Button } from '../../../shared/components/Button';
import { SelectField, TextAreaField, TextField } from '../../../shared/components/FormField';

const questionSchema = z
  .object({
    kind: z.enum(['multiple_choice', 'open']),
    text: z.string().trim().min(1, 'La pregunta es obligatoria').max(4000, 'Máximo 4000 caracteres'),
    points: z
      .string()
      .regex(/^\d{1,2}(\.\d{1,2})?$/, 'Puntos inválidos')
      .refine((v) => Number(v) > 0 && Number(v) <= 10, 'Debe estar entre 0 y 10'),
    options: z.array(z.object({ label: z.string().trim().max(1000, 'Máximo 1000 caracteres') })),
    correctIndex: z.number().nullable(),
    expectedAnswer: z.string().max(4000, 'Máximo 4000 caracteres'),
    gradingMode: z.enum(['ai', 'human']),
  })
  .superRefine((question, ctx) => {
    if (question.kind === 'multiple_choice') {
      const filled = question.options.filter((o) => o.label.trim().length > 0);
      if (filled.length < 2) {
        ctx.addIssue({ code: z.ZodIssueCode.custom, message: 'Agrega al menos 2 opciones', path: ['options'] });
      }
      if (question.correctIndex === null || !question.options[question.correctIndex]?.label.trim()) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          message: 'Selecciona cuál opción es correcta',
          path: ['correctIndex'],
        });
      }
    } else if (question.gradingMode === 'ai' && !question.expectedAnswer.trim()) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        message: 'La guía de calificación es obligatoria cuando la califica la IA',
        path: ['expectedAnswer'],
      });
    }
  });

const schema = z.object({
  title: z.string().trim().min(1, 'El título es obligatorio').max(200, 'Máximo 200 caracteres'),
  description: z.string().max(5000, 'Máximo 5000 caracteres'),
  time_limit_minutes: z
    .string()
    .regex(/^\d*$/, 'Solo números')
    .refine((v) => v === '' || (Number(v) >= 5 && Number(v) <= 480), 'Debe estar entre 5 y 480 minutos'),
  questions: z.array(questionSchema).min(1, 'Agrega al menos una pregunta').max(50, 'Máximo 50 preguntas'),
});

export type ManualExamFormValues = z.infer<typeof schema>;

function emptyQuestion(): ManualExamFormValues['questions'][number] {
  return {
    kind: 'multiple_choice',
    text: '',
    points: '1',
    options: [{ label: '' }, { label: '' }],
    correctIndex: null,
    expectedAnswer: '',
    gradingMode: 'ai',
  };
}

function toPayload(values: ManualExamFormValues): ManualExamCreate {
  return {
    title: values.title,
    description: values.description.trim() || null,
    time_limit_minutes: values.time_limit_minutes ? Number(values.time_limit_minutes) : null,
    questions: values.questions.map((q, qIndex) => {
      if (q.kind === 'multiple_choice') {
        return {
          id: qIndex + 1,
          kind: 'multiple_choice' as const,
          text: q.text,
          points: Number(q.points),
          options: q.options.map((o, oIndex) => ({ value: `opt_${qIndex + 1}_${oIndex + 1}`, label: o.label })),
          correct_value: `opt_${qIndex + 1}_${(q.correctIndex ?? 0) + 1}`,
          grading_mode: 'ai' as const,
        };
      }
      return {
        id: qIndex + 1,
        kind: 'open' as const,
        text: q.text,
        points: Number(q.points),
        expected_answer: q.expectedAnswer.trim() || null,
        grading_mode: q.gradingMode,
      };
    }),
  };
}

function toFormValues(exam?: ExamDetailRead): ManualExamFormValues {
  const questions = (exam?.questions ?? []) as Record<string, unknown>[];
  return {
    title: exam?.title ?? '',
    description: exam?.description ?? '',
    time_limit_minutes: exam?.time_limit_minutes != null ? String(exam.time_limit_minutes) : '',
    questions: questions.length
      ? questions.map((q) => {
          const options = (q.options as { value: string; label: string }[] | null) ?? [];
          const correctValue = q.correct_value as string | null;
          return {
            kind: q.kind as 'multiple_choice' | 'open',
            text: String(q.text ?? ''),
            points: String(q.points ?? '1'),
            options: options.length ? options.map((o) => ({ label: o.label })) : [{ label: '' }, { label: '' }],
            correctIndex: correctValue ? options.findIndex((o) => o.value === correctValue) : null,
            expectedAnswer: String(q.expected_answer ?? ''),
            gradingMode: (q.grading_mode as 'ai' | 'human') ?? 'ai',
          };
        })
      : [emptyQuestion()],
  };
}

function QuestionOptions({
  questionIndex,
  control,
  register,
  watch,
  setValue,
  errors,
}: {
  questionIndex: number;
  control: ReturnType<typeof useForm<ManualExamFormValues>>['control'];
  register: ReturnType<typeof useForm<ManualExamFormValues>>['register'];
  watch: ReturnType<typeof useForm<ManualExamFormValues>>['watch'];
  setValue: ReturnType<typeof useForm<ManualExamFormValues>>['setValue'];
  errors: ReturnType<typeof useForm<ManualExamFormValues>>['formState']['errors'];
}) {
  const { fields, append, remove } = useFieldArray({ control, name: `questions.${questionIndex}.options` });
  const correctIndex = watch(`questions.${questionIndex}.correctIndex`);

  return (
    <div className="space-y-2">
      {fields.map((field, optionIndex) => (
        <div key={field.id} className="flex items-start gap-2">
          <input
            type="radio"
            className="mt-3"
            name={`correct-${questionIndex}`}
            checked={correctIndex === optionIndex}
            onChange={() => setValue(`questions.${questionIndex}.correctIndex`, optionIndex)}
            aria-label={`Opción ${optionIndex + 1} es correcta`}
          />
          <div className="flex-1">
            <TextField
              label={`Opción ${optionIndex + 1}`}
              maxLength={1000}
              error={errors.questions?.[questionIndex]?.options?.[optionIndex]?.label?.message}
              {...register(`questions.${questionIndex}.options.${optionIndex}.label`)}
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
      {errors.questions?.[questionIndex]?.options?.message && (
        <p className="text-xs text-red-600">{errors.questions[questionIndex]?.options?.message}</p>
      )}
      {errors.questions?.[questionIndex]?.correctIndex?.message && (
        <p className="text-xs text-red-600">{errors.questions[questionIndex]?.correctIndex?.message}</p>
      )}
      <Button type="button" variant="secondary" size="sm" onClick={() => append({ label: '' })}>
        <Plus className="h-4 w-4" aria-hidden />
        Agregar opción
      </Button>
    </div>
  );
}

interface ManualExamFormProps {
  exam?: ExamDetailRead;
  onSubmit: (payload: ManualExamCreate) => void;
  submitting: boolean;
  onCancel: () => void;
}

export function ManualExamForm({ exam, onSubmit, submitting, onCancel }: ManualExamFormProps) {
  const {
    register,
    control,
    handleSubmit,
    watch,
    setValue,
    formState: { errors },
  } = useForm<ManualExamFormValues>({
    resolver: zodResolver(schema),
    defaultValues: toFormValues(exam),
  });
  const { fields, append, remove } = useFieldArray({ control, name: 'questions' });

  return (
    <form
      onSubmit={handleSubmit((values) => onSubmit(toPayload(values)))}
      className="space-y-5 rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-6"
      noValidate
    >
      <TextField label="Título del examen" required maxLength={200} error={errors.title?.message} {...register('title')} />
      <TextAreaField label="Descripción" rows={2} maxLength={5000} error={errors.description?.message} {...register('description')} />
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
          <Button type="button" variant="secondary" size="sm" onClick={() => append(emptyQuestion())}>
            <Plus className="h-4 w-4" aria-hidden />
            Agregar pregunta
          </Button>
        </div>
        {errors.questions?.root?.message && <p className="text-xs text-red-600">{errors.questions.root.message}</p>}

        {fields.map((field, index) => {
          const kind = watch(`questions.${index}.kind`);
          return (
            <div key={field.id} className="space-y-3 rounded-md border border-slate-200 p-4">
              <div className="flex items-start justify-between gap-2">
                <div className="flex-1 space-y-3">
                  <TextAreaField
                    label={`Pregunta ${index + 1}`}
                    rows={2}
                    maxLength={4000}
                    error={errors.questions?.[index]?.text?.message}
                    {...register(`questions.${index}.text`)}
                  />
                  <div className="grid gap-3 sm:grid-cols-2">
                    <SelectField
                      label="Tipo"
                      options={[
                        { value: 'multiple_choice', label: 'Opción múltiple' },
                        { value: 'open', label: 'Abierta' },
                      ]}
                      error={errors.questions?.[index]?.kind?.message}
                      {...register(`questions.${index}.kind`)}
                    />
                    <TextField
                      label="Puntos"
                      type="number"
                      min={0.01}
                      max={10}
                      step={0.01}
                      inputMode="decimal"
                      error={errors.questions?.[index]?.points?.message}
                      {...register(`questions.${index}.points`)}
                    />
                  </div>
                </div>
                <Button type="button" variant="ghost" size="sm" disabled={fields.length <= 1} onClick={() => remove(index)}>
                  <Trash2 className="h-4 w-4 text-red-500" aria-hidden />
                </Button>
              </div>

              {kind === 'multiple_choice' ? (
                <QuestionOptions
                  questionIndex={index}
                  control={control}
                  register={register}
                  watch={watch}
                  setValue={setValue}
                  errors={errors}
                />
              ) : (
                <div className="space-y-3">
                  <TextAreaField
                    label="Guía de calificación (no la ve el candidato)"
                    rows={2}
                    maxLength={4000}
                    error={errors.questions?.[index]?.expectedAnswer?.message}
                    {...register(`questions.${index}.expectedAnswer`)}
                  />
                  <SelectField
                    label="Quién califica esta pregunta"
                    options={[
                      { value: 'ai', label: 'IA (con la guía anterior)' },
                      { value: 'human', label: 'Humano (RH/tenant admin)' },
                    ]}
                    error={errors.questions?.[index]?.gradingMode?.message}
                    {...register(`questions.${index}.gradingMode`)}
                  />
                </div>
              )}
            </div>
          );
        })}
      </div>

      <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
        <Button type="button" variant="secondary" onClick={onCancel}>
          Cancelar
        </Button>
        <Button type="submit" loading={submitting}>
          {exam ? 'Guardar cambios' : 'Crear examen'}
        </Button>
      </div>
    </form>
  );
}
