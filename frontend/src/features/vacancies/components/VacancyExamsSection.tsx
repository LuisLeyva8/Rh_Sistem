import { Archive, ArchiveRestore, Eye, Pencil, Plus } from 'lucide-react';
import { useState } from 'react';
import { apiErrorMessage } from '../../../api/client';
import type { ManualExamCreate } from '../../../api/types';
import { Badge } from '../../../shared/components/Badge';
import { Button } from '../../../shared/components/Button';
import { TextField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';
import { Skeleton } from '../../../shared/components/Skeleton';
import { useToast } from '../../../shared/components/Toast';
import { ExamDetailModal } from './ExamDetailModal';
import { ExamStatusBadge } from './ExamStatusBadge';
import { ManualExamForm } from './ManualExamForm';
import {
  useArchiveTechnicalExam,
  useCreateManualTechnicalExam,
  useCreateTechnicalExam,
  useTechnicalExamDetail,
  useUnarchiveTechnicalExam,
  useUpdateManualTechnicalExam,
  useVacancyTechnicalExams,
} from '../hooks/useTechnicalExams';

function ManualExamModal({
  vacancyId,
  editExamId,
  creating,
  onClose,
}: {
  vacancyId: string;
  editExamId: string | null;
  creating: boolean;
  onClose: () => void;
}) {
  const { toast } = useToast();
  const createManual = useCreateManualTechnicalExam(vacancyId);
  const updateManual = useUpdateManualTechnicalExam(vacancyId);
  const { data: exam } = useTechnicalExamDetail(editExamId);
  const open = creating || Boolean(editExamId);

  function handleSubmit(payload: ManualExamCreate) {
    if (editExamId) {
      updateManual.mutate(
        { examId: editExamId, payload },
        {
          onSuccess: () => {
            toast('success', 'Examen actualizado');
            onClose();
          },
          onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo actualizar el examen')),
        },
      );
      return;
    }
    createManual.mutate(payload, {
      onSuccess: () => {
        toast('success', 'Examen creado');
        onClose();
      },
      onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo crear el examen')),
    });
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={editExamId ? 'Editar examen' : 'Crear examen manual'}
      maxWidthClassName="max-w-2xl"
    >
      <div className="max-h-[75vh] overflow-y-auto">
        {open && (
          <ManualExamForm
            exam={editExamId ? exam : undefined}
            onSubmit={handleSubmit}
            submitting={createManual.isPending || updateManual.isPending}
            onCancel={onClose}
          />
        )}
      </div>
    </Modal>
  );
}

export function VacancyExamsSection({ vacancyId }: { vacancyId: string }) {
  const [showArchived, setShowArchived] = useState(false);
  const { data: exams, isLoading } = useVacancyTechnicalExams(vacancyId, {
    poll: true,
    includeArchived: showArchived,
  });
  const create = useCreateTechnicalExam(vacancyId);
  const archive = useArchiveTechnicalExam(vacancyId);
  const unarchive = useUnarchiveTechnicalExam(vacancyId);
  const { toast } = useToast();
  const [questionCount, setQuestionCount] = useState('20');
  const [timeLimit, setTimeLimit] = useState('');
  const [detailExamId, setDetailExamId] = useState<string | null>(null);
  const [creatingManual, setCreatingManual] = useState(false);
  const [editExamId, setEditExamId] = useState<string | null>(null);

  return (
    <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-sm font-semibold text-slate-700">Exámenes técnicos</h2>
        <label className="flex items-center gap-2 text-xs text-slate-500">
          <input
            type="checkbox"
            checked={showArchived}
            onChange={(event) => setShowArchived(event.target.checked)}
          />
          Ver archivados
        </label>
      </div>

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
        <Button variant="secondary" onClick={() => setCreatingManual(true)}>
          <Plus className="h-4 w-4" aria-hidden />
          Crear manualmente
        </Button>
      </div>

      {isLoading && <Skeleton className="h-20 w-full" />}
      {exams && exams.length === 0 && <p className="text-sm text-slate-500">Sin exámenes generados para esta vacante.</p>}
      {exams && exams.length > 0 && (
        <ul className="space-y-2">
          {exams.map((exam) => (
            <li key={exam.id} className="flex items-center justify-between rounded-[var(--rc-radius)] border border-slate-200 p-3 text-sm">
              <div>
                <div className="flex items-center gap-2">
                  <p className="font-medium text-slate-800">{exam.title}</p>
                  <Badge tone={exam.source === 'manual' ? 'indigo' : 'slate'}>
                    {exam.source === 'manual' ? 'Manual' : 'IA'}
                  </Badge>
                </div>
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
                {exam.status === 'ready' && (
                  <Button size="sm" variant="ghost" onClick={() => setEditExamId(exam.id)}>
                    <Pencil className="h-4 w-4" aria-hidden />
                  </Button>
                )}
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
                {exam.status === 'archived' && (
                  <Button
                    size="sm"
                    variant="ghost"
                    loading={unarchive.isPending}
                    onClick={() =>
                      unarchive.mutate(exam.id, {
                        onSuccess: () => toast('success', 'Examen restaurado'),
                        onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo restaurar')),
                      })
                    }
                  >
                    <ArchiveRestore className="h-4 w-4" aria-hidden />
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}

      <ExamDetailModal examId={detailExamId} onClose={() => setDetailExamId(null)} />
      <ManualExamModal
        vacancyId={vacancyId}
        creating={creatingManual}
        editExamId={editExamId}
        onClose={() => {
          setCreatingManual(false);
          setEditExamId(null);
        }}
      />
    </section>
  );
}
