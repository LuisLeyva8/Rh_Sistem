import { Archive, Eye, Plus } from 'lucide-react';
import { useState } from 'react';
import { apiErrorMessage } from '../../../api/client';
import { Button } from '../../../shared/components/Button';
import { TextField } from '../../../shared/components/FormField';
import { Skeleton } from '../../../shared/components/Skeleton';
import { useToast } from '../../../shared/components/Toast';
import { ExamDetailModal } from './ExamDetailModal';
import { ExamStatusBadge } from './ExamStatusBadge';
import { useArchiveTechnicalExam, useCreateTechnicalExam, useVacancyTechnicalExams } from '../hooks/useTechnicalExams';

export function VacancyExamsSection({ vacancyId }: { vacancyId: string }) {
  const { data: exams, isLoading } = useVacancyTechnicalExams(vacancyId, { poll: true });
  const create = useCreateTechnicalExam(vacancyId);
  const archive = useArchiveTechnicalExam(vacancyId);
  const { toast } = useToast();
  const [questionCount, setQuestionCount] = useState('20');
  const [timeLimit, setTimeLimit] = useState('');
  const [detailExamId, setDetailExamId] = useState<string | null>(null);

  return (
    <section className="rounded-lg border border-slate-200 bg-white p-5">
      <h2 className="mb-3 text-sm font-semibold text-slate-700">Exámenes técnicos</h2>

      <div className="mb-4 flex flex-wrap items-end gap-2">
        <TextField
          label="Núm. de preguntas"
          inputMode="numeric"
          value={questionCount}
          onChange={(event) => setQuestionCount(event.target.value)}
        />
        <TextField
          label="Límite de tiempo (minutos)"
          inputMode="numeric"
          placeholder="Sin límite"
          value={timeLimit}
          onChange={(event) => setTimeLimit(event.target.value)}
        />
        <Button
          loading={create.isPending}
          onClick={() =>
            create.mutate(
              { question_count: Number(questionCount) || 20, time_limit_minutes: timeLimit ? Number(timeLimit) : null },
              {
                onSuccess: () => toast('info', 'Generando examen con IA; puede tardar unos minutos'),
                onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo generar el examen')),
              },
            )
          }
        >
          <Plus className="h-4 w-4" aria-hidden />
          Generar examen
        </Button>
      </div>

      {isLoading && <Skeleton className="h-20 w-full" />}
      {exams && exams.length === 0 && <p className="text-sm text-slate-500">Sin exámenes generados para esta vacante.</p>}
      {exams && exams.length > 0 && (
        <ul className="space-y-2">
          {exams.map((exam) => (
            <li key={exam.id} className="flex items-center justify-between rounded-md border border-slate-200 p-3 text-sm">
              <div>
                <p className="font-medium text-slate-800">{exam.title}</p>
                <p className="text-xs text-slate-500">
                  {exam.question_count} preguntas
                  {exam.time_limit_minutes != null ? ` · ${exam.time_limit_minutes} min` : ''}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <ExamStatusBadge status={exam.status} />
                <Button size="sm" variant="ghost" onClick={() => setDetailExamId(exam.id)}>
                  <Eye className="h-4 w-4" aria-hidden />
                </Button>
                {exam.status !== 'archived' && (
                  <Button
                    size="sm"
                    variant="ghost"
                    loading={archive.isPending}
                    onClick={() =>
                      archive.mutate(exam.id, {
                        onSuccess: () => toast('success', 'Examen archivado'),
                        onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo archivar')),
                      })
                    }
                  >
                    <Archive className="h-4 w-4" aria-hidden />
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}

      <ExamDetailModal examId={detailExamId} onClose={() => setDetailExamId(null)} />
    </section>
  );
}
