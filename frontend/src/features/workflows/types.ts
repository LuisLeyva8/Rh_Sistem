import type { BadgeTone } from '../../shared/components/Badge';
import type { WorkflowTemplateStatus } from '../../api/types';

export const WORKFLOW_TEMPLATE_STATUS_TONES: Record<WorkflowTemplateStatus, BadgeTone> = {
  draft: 'slate',
  published: 'green',
  archived: 'amber',
};

export function toOptions<T extends string>(labels: Record<T, string>) {
  return (Object.entries(labels) as [T, string][]).map(([value, label]) => ({ value, label }));
}
