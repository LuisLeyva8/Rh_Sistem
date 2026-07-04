import type { BadgeTone } from '../../../shared/components/Badge';
import { Badge } from '../../../shared/components/Badge';
import type { ExamStatus } from '../../../api/types';

const LABELS: Record<ExamStatus, string> = {
  generating: 'Generando…',
  ready: 'Listo',
  failed: 'Falló',
  archived: 'Archivado',
};

const TONES: Record<ExamStatus, BadgeTone> = {
  generating: 'amber',
  ready: 'green',
  failed: 'red',
  archived: 'slate',
};

export function ExamStatusBadge({ status }: { status: ExamStatus }) {
  return <Badge tone={TONES[status]}>{LABELS[status]}</Badge>;
}
