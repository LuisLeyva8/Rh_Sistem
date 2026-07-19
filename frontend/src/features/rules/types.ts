import type { ConditionField, ConditionLeaf, RuleAction, RuleCondition, RuleEventType } from '../../api/types';

export const RULE_EVENT_TYPE_LABELS: Record<RuleEventType, string> = {
  state_changed: 'Cambio de estado',
  schedule: 'Programado',
};

export const CONDITION_FIELD_LABELS: Record<ConditionField, string> = {
  state: 'Estado',
  source: 'Origen',
  vacancy_id: 'Vacante (ID)',
  ai_match_score: 'Match IA (%)',
  days_in_state: 'Días en el estado',
  psychometric_score: 'Puntaje psicométrico',
  technical_exam_score: 'Puntaje examen técnico',
};

export const CONDITION_OP_LABELS: Record<ConditionLeaf['op'], string> = {
  eq: '=',
  ne: '≠',
  gt: '>',
  gte: '≥',
  lt: '<',
  lte: '≤',
  in: 'en la lista',
  not_in: 'no está en la lista',
};

export const NUMERIC_FIELDS: ConditionField[] = [
  'ai_match_score',
  'days_in_state',
  'psychometric_score',
  'technical_exam_score',
];

export type ActionType = RuleAction['type'];

export const ACTION_TYPE_LABELS: Record<ActionType, string> = {
  transition_state: 'Cambiar estado del candidato',
  advance_workflow: 'Avanzar workflow',
  analyze_cv: 'Analizar CV con IA',
  send_message: 'Enviar mensaje',
};

/** Nuestro constructor solo edita `ConditionLeaf` sueltos o `ConditionGroup{all:[...]}` planos (AND). */
export function isSimpleCondition(condition: unknown): condition is ConditionLeaf | { all: ConditionLeaf[] } {
  if (!condition || typeof condition !== 'object') return false;
  const c = condition as Record<string, unknown>;
  if ('field' in c && 'op' in c) return true;
  if ('all' in c && Array.isArray(c.all) && !('any' in c)) {
    return c.all.every((item) => item && typeof item === 'object' && 'field' in item && 'op' in item);
  }
  return false;
}

export function toLeaves(condition: RuleCondition | Record<string, unknown>): ConditionLeaf[] {
  const c = condition as Record<string, unknown>;
  if ('field' in c) return [condition as ConditionLeaf];
  if ('all' in c && Array.isArray(c.all)) return c.all as ConditionLeaf[];
  return [];
}

export function toOptions<T extends string>(labels: Record<T, string>) {
  return (Object.entries(labels) as [T, string][]).map(([value, label]) => ({ value, label }));
}
