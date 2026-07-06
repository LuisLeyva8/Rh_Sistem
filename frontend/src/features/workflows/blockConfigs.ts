import { z } from 'zod';
import type { BlockType } from '../../api/types';

/**
 * Espejo de `CONFIG_SCHEMAS` en `backend/app/modules/workflows/blocks.py`.
 * Cada schema valida y coacciona (`z.coerce`) los valores crudos del formulario
 * (inputs siempre entregan string/boolean) a la forma final que espera el backend.
 */
const optionalScore = z.preprocess(
  (value) => (value === '' || value === undefined ? null : value),
  z.union([z.coerce.number().min(0, 'Debe ser 0-100').max(100, 'Debe ser 0-100'), z.null()]),
);

const optionalUuid = z.preprocess(
  (value) => (value === '' || value === undefined ? null : value),
  z.union([z.string().uuid('ID inválido'), z.null()]),
);

const optionalText = z.preprocess(
  (value) => (value === '' || value === undefined ? null : value),
  z.union([z.string(), z.null()]),
);

const commaListToArray = z.preprocess((value) => {
  if (Array.isArray(value)) return value;
  if (typeof value === 'string') {
    return value
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean);
  }
  return value;
}, z.array(z.string().min(1)).min(1, 'Agrega al menos un documento'));

export const CONFIG_SCHEMAS: Record<BlockType, z.ZodTypeAny> = {
  cv_reception: z.object({ require_cv: z.boolean() }),
  ai_analysis: z.object({ min_match_score: optionalScore }),
  send_message: z.object({
    channel: z.enum(['email', 'whatsapp', 'sms']),
    template_code: z.string().trim().min(1, 'La plantilla es obligatoria').max(100),
  }),
  psychometric_test: z.object({ test_id: optionalUuid, passing_score: optionalScore }),
  technical_exam: z.object({
    question_count: z.coerce.number().int().min(5, 'Mínimo 5').max(50, 'Máximo 50'),
    passing_score: optionalScore,
  }),
  interview: z.object({
    interview_type: z.enum(['hr', 'technical']),
    duration_minutes: z.coerce.number().int().min(15, 'Mínimo 15').max(480, 'Máximo 480'),
  }),
  document_request: z.object({ documents: commaListToArray }),
  evaluation_capture: z.object({ form_name: optionalText }),
  reference_check: z.object({
    min_references: z.coerce.number().int().min(1, 'Mínimo 1').max(10, 'Máximo 10'),
  }),
  job_offer: z.object({
    expires_in_days: z.coerce.number().int().min(1, 'Mínimo 1').max(90, 'Máximo 90'),
  }),
  hiring: z.object({}),
  rejection: z.object({ notify_candidate: z.boolean() }),
};

/** Defaults crudos de formulario (espejo de los defaults Pydantic de cada bloque). */
export const CONFIG_DEFAULTS: Record<BlockType, Record<string, unknown>> = {
  cv_reception: { require_cv: true },
  ai_analysis: { min_match_score: '' },
  send_message: { channel: 'email', template_code: '' },
  psychometric_test: { test_id: '', passing_score: '' },
  technical_exam: { question_count: 20, passing_score: '' },
  interview: { interview_type: 'hr', duration_minutes: 60 },
  document_request: { documents: '' },
  evaluation_capture: { form_name: '' },
  reference_check: { min_references: 1 },
  job_offer: { expires_in_days: 7 },
  hiring: {},
  rejection: { notify_candidate: true },
};

/** Convierte un `config` ya guardado (tipado, del backend) a valores crudos de formulario. */
export function configToFormValues(blockType: BlockType, config: Record<string, unknown>): Record<string, unknown> {
  switch (blockType) {
    case 'cv_reception':
      return { require_cv: config.require_cv ?? true };
    case 'ai_analysis':
      return { min_match_score: config.min_match_score != null ? String(config.min_match_score) : '' };
    case 'send_message':
      return { channel: config.channel ?? 'email', template_code: config.template_code ?? '' };
    case 'psychometric_test':
      return {
        test_id: config.test_id ?? '',
        passing_score: config.passing_score != null ? String(config.passing_score) : '',
      };
    case 'technical_exam':
      return {
        question_count: config.question_count ?? 20,
        passing_score: config.passing_score != null ? String(config.passing_score) : '',
      };
    case 'interview':
      return { interview_type: config.interview_type ?? 'hr', duration_minutes: config.duration_minutes ?? 60 };
    case 'document_request':
      return { documents: Array.isArray(config.documents) ? config.documents.join(', ') : '' };
    case 'evaluation_capture':
      return { form_name: config.form_name ?? '' };
    case 'reference_check':
      return { min_references: config.min_references ?? 1 };
    case 'job_offer':
      return { expires_in_days: config.expires_in_days ?? 7 };
    case 'hiring':
      return {};
    case 'rejection':
      return { notify_candidate: config.notify_candidate ?? true };
  }
}
