import type { BadgeTone } from '../../shared/components/Badge';
import type {
  DocumentType,
  ExamResultStatus,
  InterviewKind,
  InterviewStatus,
  MessageChannel,
  MessageStatus,
  ProctoringEventType,
  ProctoringSeverity,
  ResultStatus,
} from '../../api/types';

export const DOCUMENT_TYPE_LABELS: Record<DocumentType, string> = {
  cv: 'CV',
  identification: 'Identificación',
  proof_of_address: 'Comprobante de domicilio',
  certificate: 'Certificado',
  other: 'Otro',
};

export const RESULT_STATUS_LABELS: Record<ResultStatus, string> = {
  pending: 'Pendiente',
  completed: 'Completado',
  cancelled: 'Cancelado',
};

export const RESULT_STATUS_TONES: Record<ResultStatus, BadgeTone> = {
  pending: 'amber',
  completed: 'green',
  cancelled: 'slate',
};

export const EXAM_RESULT_STATUS_LABELS: Record<ExamResultStatus, string> = {
  pending: 'Pendiente',
  submitted: 'Enviado',
  pending_review: 'En revisión manual',
  graded: 'Calificado',
  cancelled: 'Cancelado',
};

export const EXAM_RESULT_STATUS_TONES: Record<ExamResultStatus, BadgeTone> = {
  pending: 'amber',
  submitted: 'sky',
  pending_review: 'indigo',
  graded: 'green',
  cancelled: 'slate',
};

export const INTERVIEW_KIND_LABELS: Record<InterviewKind, string> = {
  hr: 'RH',
  technical: 'Técnica',
};

export const INTERVIEW_STATUS_LABELS: Record<InterviewStatus, string> = {
  scheduled: 'Agendada',
  completed: 'Completada',
  cancelled: 'Cancelada',
  no_show: 'No se presentó',
};

export const INTERVIEW_STATUS_TONES: Record<InterviewStatus, BadgeTone> = {
  scheduled: 'sky',
  completed: 'green',
  cancelled: 'slate',
  no_show: 'red',
};

export const MESSAGE_CHANNEL_LABELS: Record<MessageChannel, string> = {
  email: 'Correo',
  whatsapp: 'WhatsApp -- proximamente',
  sms: 'SMS -- proximamente',
};

export const MESSAGE_STATUS_LABELS: Record<MessageStatus, string> = {
  queued: 'En cola',
  sent: 'Enviado',
  failed: 'Fallido',
};

export const MESSAGE_STATUS_TONES: Record<MessageStatus, BadgeTone> = {
  queued: 'amber',
  sent: 'green',
  failed: 'red',
};

export const PROCTORING_EVENT_LABELS: Record<ProctoringEventType, string> = {
  tab_switch: 'Cambio de pestaña',
  window_blur: 'Desviación de la atención',
  fullscreen_exit: 'Salió de pantalla completa',
  face_missing: 'Rostro no detectado',
  multiple_faces: 'Múltiples rostros',
  forbidden_device: 'Dispositivo no permitido',
  paste: 'Pegado de texto',
  voice_detected: 'Voz/ruido detectado',
  camera_lost: 'Cámara desconectada',
  other: 'Otro',
};

export const PROCTORING_SEVERITY_TONES: Record<ProctoringSeverity, BadgeTone> = {
  low: 'slate',
  medium: 'amber',
  high: 'red',
};

export function toOptions<T extends string>(labels: Record<T, string>) {
  return (Object.entries(labels) as [T, string][]).map(([value, label]) => ({ value, label }));
}
