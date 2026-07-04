import { ArrowLeft } from 'lucide-react';
import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { EmptyState } from '../../../shared/components/EmptyState';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Skeleton } from '../../../shared/components/Skeleton';
import { AiTab } from '../components/tabs/AiTab';
import { DocumentsTab } from '../components/tabs/DocumentsTab';
import { EvaluationsTab } from '../components/tabs/EvaluationsTab';
import { InterviewsTab } from '../components/tabs/InterviewsTab';
import { MessagesTab } from '../components/tabs/MessagesTab';
import { ProctoringTab } from '../components/tabs/ProctoringTab';
import { TimelineTab } from '../components/tabs/TimelineTab';
import { CandidateStateBadge } from '../components/CandidateStateBadge';
import { useCandidate } from '../hooks/useCandidates';

const TABS = [
  { key: 'timeline', label: 'Timeline', render: TimelineTab },
  { key: 'evaluations', label: 'Evaluaciones', render: EvaluationsTab },
  { key: 'interviews', label: 'Entrevistas', render: InterviewsTab },
  { key: 'documents', label: 'Documentos', render: DocumentsTab },
  { key: 'messages', label: 'Mensajes', render: MessagesTab },
  { key: 'ai', label: 'IA', render: AiTab },
  { key: 'proctoring', label: 'Proctoring', render: ProctoringTab },
] as const;

export function CandidateDetailPage() {
  const { candidateId = '' } = useParams();
  const [tab, setTab] = useState<(typeof TABS)[number]['key']>('timeline');
  const { data: candidate, isLoading, isError } = useCandidate(candidateId);

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-1/3" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (isError || !candidate) {
    return (
      <EmptyState
        title="Candidato no encontrado"
        description="Puede que haya sido eliminado o que no tengas acceso a él."
        action={
          <Link to="/candidates">
            <span className="text-sm text-indigo-600 hover:underline">Volver al listado</span>
          </Link>
        }
      />
    );
  }

  const ActiveTab = TABS.find((t) => t.key === tab)?.render ?? TimelineTab;

  return (
    <div>
      <Link
        to="/candidates"
        className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden />
        Candidatos
      </Link>

      <PageHeader
        title={candidate.full_name}
        description={candidate.email}
        actions={<CandidateStateBadge state={candidate.state} />}
      />

      <div className="mb-4 flex flex-wrap gap-1 border-b border-slate-200">
        {TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`border-b-2 px-3 py-2 text-sm font-medium transition-colors ${
              tab === t.key
                ? 'border-indigo-600 text-indigo-600'
                : 'border-transparent text-slate-500 hover:text-slate-700'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      <ActiveTab candidate={candidate} />
    </div>
  );
}
