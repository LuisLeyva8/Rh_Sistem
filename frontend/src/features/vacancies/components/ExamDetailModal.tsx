import { Modal } from '../../../shared/components/Modal';
import { Skeleton } from '../../../shared/components/Skeleton';
import { useTechnicalExamDetail } from '../hooks/useTechnicalExams';
import { ExamStatusBadge } from './ExamStatusBadge';

export function ExamDetailModal({ examId, onClose }: { examId: string | null; onClose: () => void }) {
  const { data: exam, isLoading } = useTechnicalExamDetail(examId);

  return (
    <Modal
      open={Boolean(examId)}
      onClose={onClose}
      title={exam?.title ?? 'Examen técnico'}
      maxWidthClassName="max-w-2xl"
    >
      {isLoading && <Skeleton className="h-48 w-full" />}
      {exam && (
        <div className="max-h-[60vh] space-y-4 overflow-y-auto">
          <div className="flex flex-wrap items-center gap-2 text-sm text-slate-600">
            <ExamStatusBadge status={exam.status} />
            <span>{exam.question_count} preguntas</span>
            {exam.time_limit_minutes != null && <span>· {exam.time_limit_minutes} min</span>}
          </div>
          {exam.generation_error && (
            <p className="rounded-md bg-red-50 p-2 text-sm text-red-700">{exam.generation_error}</p>
          )}
          {exam.questions && exam.questions.length > 0 && (
            <ol className="space-y-3">
              {exam.questions.map((question, index) => (
                <li key={index} className="overflow-x-auto rounded-[var(--rc-radius)] border border-slate-200 p-3 text-sm">
                  <pre className="whitespace-pre-wrap break-words font-sans text-slate-700">
                    {JSON.stringify(question, null, 2)}
                  </pre>
                </li>
              ))}
            </ol>
          )}
          {(!exam.questions || exam.questions.length === 0) && (
            <p className="text-sm text-slate-500">Sin preguntas disponibles todavía.</p>
          )}
        </div>
      )}
    </Modal>
  );
}
