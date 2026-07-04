import type { BadgeTone } from '../../../shared/components/Badge';
import { Badge } from '../../../shared/components/Badge';
import type { CandidateState } from '../../../api/types';
import { CANDIDATE_STATE_LABELS } from '../../../shared/utils/labels';

const TONES: Record<CandidateState, BadgeTone> = {
  new: 'slate',
  invited: 'sky',
  psychometric_pending: 'amber',
  psychometric_done: 'sky',
  technical_exam: 'amber',
  hr_interview: 'indigo',
  technical_interview: 'indigo',
  job_offer: 'green',
  hired: 'green',
  rejected: 'red',
};

export function CandidateStateBadge({ state }: { state: CandidateState }) {
  return <Badge tone={TONES[state]}>{CANDIDATE_STATE_LABELS[state]}</Badge>;
}
