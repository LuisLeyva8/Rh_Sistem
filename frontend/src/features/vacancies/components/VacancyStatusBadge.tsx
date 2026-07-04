import { Badge } from '../../../shared/components/Badge';
import type { VacancyStatus } from '../../../api/types';
import { VACANCY_STATUS_LABELS, VACANCY_STATUS_TONES } from '../types';

export function VacancyStatusBadge({ status }: { status: VacancyStatus }) {
  return <Badge tone={VACANCY_STATUS_TONES[status]}>{VACANCY_STATUS_LABELS[status]}</Badge>;
}
