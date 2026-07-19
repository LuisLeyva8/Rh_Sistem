import type {
  BlockType,
  CandidateState,
  ExecutionMode,
  Recommendation,
  StateTrigger,
  TenantStatus,
  TenantTextSize,
  TenantThemeStyle,
  UserStatus,
  WorkflowInstanceStatus,
  WorkflowStepStatus,
  WorkflowTemplateStatus,
} from '../../api/types';

/** Orden canónico del embudo (enum `CandidateState` del backend). */
export const CANDIDATE_STATE_ORDER: CandidateState[] = [
  'new',
  'invited',
  'psychometric_pending',
  'psychometric_done',
  'technical_exam',
  'hr_interview',
  'technical_interview',
  'job_offer',
  'hired',
  'rejected',
];

export const CANDIDATE_STATE_LABELS: Record<CandidateState, string> = {
  new: 'Nuevo',
  invited: 'Invitado',
  psychometric_pending: 'Psicométrico pendiente',
  psychometric_done: 'Psicométrico completado',
  technical_exam: 'Examen técnico',
  hr_interview: 'Entrevista RH',
  technical_interview: 'Entrevista técnica',
  job_offer: 'Oferta laboral',
  hired: 'Contratado',
  rejected: 'Rechazado',
};

export const BLOCK_TYPE_LABELS: Record<BlockType, string> = {
  cv_reception: 'Recepción de CV',
  ai_analysis: 'Análisis IA',
  send_message: 'Enviar mensaje',
  psychometric_test: 'Prueba psicométrica',
  technical_exam: 'Examen técnico',
  interview: 'Entrevista',
  document_request: 'Solicitud de documentos',
  evaluation_capture: 'Captura de evaluación',
  reference_check: 'Verificación de referencias',
  job_offer: 'Oferta laboral',
  hiring: 'Contratación',
  rejection: 'Rechazo',
};

export const EXECUTION_MODE_LABELS: Record<ExecutionMode, string> = {
  automatic: 'Automático',
  manual: 'Manual',
};

export const WORKFLOW_STEP_STATUS_LABELS: Record<WorkflowStepStatus, string> = {
  pending: 'Pendiente',
  active: 'Activo',
  completed: 'Completado',
  skipped: 'Omitido',
};

export const WORKFLOW_INSTANCE_STATUS_LABELS: Record<WorkflowInstanceStatus, string> = {
  active: 'Activo',
  completed: 'Completado',
  cancelled: 'Cancelado',
};

export const WORKFLOW_TEMPLATE_STATUS_LABELS: Record<WorkflowTemplateStatus, string> = {
  draft: 'Borrador',
  published: 'Publicado',
  archived: 'Archivado',
};

export const STATE_TRIGGER_LABELS: Record<StateTrigger, string> = {
  manual: 'Manual',
  workflow: 'Workflow',
  rule: 'Regla',
  candidate: 'Candidato',
};

export const USER_STATUS_LABELS: Record<UserStatus, string> = {
  active: 'Activo',
  inactive: 'Inactivo',
  pending_verification: 'Verificación pendiente',
};

export const RECOMMENDATION_LABELS: Record<Recommendation, string> = {
  strong_yes: 'Definitivamente sí',
  yes: 'Sí',
  neutral: 'Neutral',
  no: 'No',
  strong_no: 'Definitivamente no',
};

export const TENANT_STATUS_LABELS: Record<TenantStatus, string> = {
  active: 'Activa',
  suspended: 'Suspendida',
  blocked_payment: 'Bloqueada por pago',
  cancelled: 'Cancelada',
};

export const THEME_STYLE_LABELS: Record<TenantThemeStyle, string> = {
  minimalism: 'Minimalismo',
  neumorphism: 'Neumorfismo',
  skeuomorphism: 'Skeuomorfismo',
  aurora: 'Aurora UI',
  illustrative: 'Ilustrativo / Doodle',
  glassmorphism: 'Glassmorfismo',
  claymorphism: 'Claymorfismo',
  liquid_glass: 'Liquid Glass',
};

export const THEME_STYLE_ORDER: TenantThemeStyle[] = [
  'minimalism',
  'neumorphism',
  'skeuomorphism',
  'aurora',
  'illustrative',
  'glassmorphism',
  'claymorphism',
  'liquid_glass',
];

export const TEXT_SIZE_LABELS: Record<TenantTextSize, string> = {
  small: 'Chico',
  medium: 'Mediano',
  large: 'Grande',
};

export const TEXT_SIZE_ORDER: TenantTextSize[] = ['small', 'medium', 'large'];

/** Escala la interfaz completa (root font-size, del que dependen los rem de
 * Tailwind): aplicado en `documentElement` por ApplyTenantTheme/PortalLayout. */
export const TEXT_SIZE_PX: Record<TenantTextSize, string> = {
  small: '14px',
  medium: '16px',
  large: '18px',
};

/** dd/mm/aaaa para es-MX; '—' si es null. */
export function formatDate(value: string | null | undefined): string {
  if (!value) return '—';
  return new Date(value).toLocaleDateString('es-MX', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  });
}

/** dd/mm/aaaa hh:mm para es-MX; '—' si es null. */
export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—';
  return new Date(value).toLocaleString('es-MX', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function formatMoney(value: number | string | null | undefined, currency = 'MXN'): string {
  if (value === null || value === undefined || value === '') return '—';
  const amount = typeof value === 'string' ? Number(value) : value;
  if (Number.isNaN(amount)) return '—';
  return amount.toLocaleString('es-MX', { style: 'currency', currency, maximumFractionDigits: 0 });
}
