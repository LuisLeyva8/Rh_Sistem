import type { BadgeTone } from '../../shared/components/Badge';
import type {
  ContractType,
  RecruitmentSource,
  Seniority,
  VacancyStatus,
  WorkMode,
} from '../../api/types';

export const VACANCY_STATUS_LABELS: Record<VacancyStatus, string> = {
  draft: 'Borrador',
  open: 'Abierta',
  paused: 'Pausada',
  closed: 'Cerrada',
  cancelled: 'Cancelada',
};

export const VACANCY_STATUS_TONES: Record<VacancyStatus, BadgeTone> = {
  draft: 'slate',
  open: 'green',
  paused: 'amber',
  closed: 'indigo',
  cancelled: 'red',
};

export const CONTRACT_TYPE_LABELS: Record<ContractType, string> = {
  permanent: 'Indeterminado',
  temporary: 'Temporal',
  project: 'Por proyecto',
  internship: 'Prácticas',
};

export const WORK_MODE_LABELS: Record<WorkMode, string> = {
  onsite: 'Presencial',
  remote: 'Remoto',
  hybrid: 'Híbrido',
};

export const SENIORITY_LABELS: Record<Seniority, string> = {
  junior: 'Junior',
  mid: 'Mid',
  senior: 'Senior',
  lead: 'Lead',
};

export const SOURCE_LABELS: Record<RecruitmentSource, string> = {
  indeed: 'Indeed',
  occ: 'OCC',
  computrabajo: 'Computrabajo',
  linkedin: 'LinkedIn',
  internal: 'Interna',
  facebook: 'Facebook',
  manual: 'Manual',
  public_board: 'Bolsa de trabajo',
};

/** Options `{value,label}` para selects, derivadas de los labels. */
export function toOptions<T extends string>(labels: Record<T, string>) {
  return (Object.entries(labels) as [T, string][]).map(([value, label]) => ({ value, label }));
}
