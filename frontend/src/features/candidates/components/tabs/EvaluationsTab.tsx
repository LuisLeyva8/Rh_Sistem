import { FileText, Upload } from 'lucide-react';
import { useRef, useState, type ChangeEvent } from 'react';
import { apiErrorMessage } from '../../../../api/client';
import type { CandidateRead, ExamResultRead } from '../../../../api/types';
import { Badge } from '../../../../shared/components/Badge';
import { Button } from '../../../../shared/components/Button';
import { SelectField } from '../../../../shared/components/FormField';
import { Modal } from '../../../../shared/components/Modal';
import { Skeleton } from '../../../../shared/components/Skeleton';
import { useToast } from '../../../../shared/components/Toast';
import { formatDateTime } from '../../../../shared/utils/labels';
import {
  useAssignPsychometricTest,
  useAssignTechnicalExam,
  useCancelExamAssignment,
  useCancelPsychometricAssignment,
  useCandidateExamResults,
  useCandidatePsychometrics,
  usePsychometricTests,
  useUploadExamScan,
  useVacancyExams,
} from '../../hooks/useCandidateEvaluations';
import { EXAM_RESULT_STATUS_LABELS, EXAM_RESULT_STATUS_TONES, RESULT_STATUS_LABELS, RESULT_STATUS_TONES } from '../../types';

/** `grading_detail` es `Dict[str, Any][]` sin schema fijo (calificación IA); se muestra crudo. */
function GradingDetailModal({ result, onClose }: { result: ExamResultRead | null; onClose: () => void }) {
  return (
    <Modal open={Boolean(result)} onClose={onClose} title={`Calificación · ${result?.exam_title ?? ''}`}>
      <div className="max-h-[60vh] space-y-2 overflow-y-auto">
        {(result?.grading_detail ?? []).map((item, index) => (
          <pre key={index} className="whitespace-pre-wrap break-words rounded-md bg-slate-50 p-2 text-xs text-slate-700">
            {JSON.stringify(item, null, 2)}
          </pre>
        ))}
        {(!result?.grading_detail || result.grading_detail.length === 0) && (
          <p className="text-sm text-slate-500">Sin detalle de calificación.</p>
        )}
      </div>
    </Modal>
  );
}

function PsychometricSection({ candidate }: { candidate: CandidateRead }) {
  const { data: results, isLoading } = useCandidatePsychometrics(candidate.id);
  const { data: tests } = usePsychometricTests();
  const assign = useAssignPsychometricTest(candidate.id);
  const cancel = useCancelPsychometricAssignment(candidate.id);
  const { toast } = useToast();
  const [testId, setTestId] = useState('');

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end gap-2">
        <SelectField
          label="Asignar prueba psicométrica"
          placeholder="Selecciona…"
          options={(tests ?? []).map((t) => ({ value: t.id, label: t.name }))}
          value={testId}
          onChange={(event) => setTestId(event.target.value)}
        />
        <Button
          size="sm"
          disabled={!testId}
          loading={assign.isPending}
          onClick={() =>
            assign.mutate(
              { test_id: testId, expires_in_days: 7 },
              {
                onSuccess: () => {
                  setTestId('');
                  toast('success', 'Prueba asignada; enlace generado');
                },
                onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo asignar la prueba')),
              },
            )
          }
        >
          Asignar
        </Button>
      </div>

      {isLoading && <Skeleton className="h-16 w-full" />}
      {results && results.length === 0 && <p className="text-sm text-slate-500">Sin pruebas asignadas.</p>}
      {results && results.length > 0 && (
        <ul className="space-y-2">
          {results.map((result) => (
            <li
              key={result.id}
              className="flex items-center justify-between rounded-md border border-slate-200 bg-white p-3 text-sm"
            >
              <div>
                <p className="font-medium text-slate-800">{result.test_name}</p>
                <p className="text-xs text-slate-500">
                  {result.score != null ? `Puntaje: ${result.score}` : 'Sin calificar'} ·{' '}
                  {formatDateTime(result.completed_at ?? result.created_at)}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Badge tone={RESULT_STATUS_TONES[result.status]}>{RESULT_STATUS_LABELS[result.status]}</Badge>
                {result.status === 'pending' && (
                  <Button size="sm" variant="ghost" loading={cancel.isPending} onClick={() => cancel.mutate(result.id)}>
                    Cancelar
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function TechnicalExamSection({ candidate }: { candidate: CandidateRead }) {
  const { data: results, isLoading } = useCandidateExamResults(candidate.id);
  const { data: exams } = useVacancyExams(candidate.vacancy_id);
  const assign = useAssignTechnicalExam(candidate.id);
  const cancel = useCancelExamAssignment(candidate.id);
  const uploadScan = useUploadExamScan(candidate.id);
  const { toast } = useToast();
  const [examId, setExamId] = useState('');
  const [gradingResult, setGradingResult] = useState<ExamResultRead | null>(null);
  const scanInputRef = useRef<HTMLInputElement>(null);
  const scanTargetRef = useRef<string | null>(null);

  const onScanFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    const resultId = scanTargetRef.current;
    if (!file || !resultId) return;
    uploadScan.mutate(
      { resultId, file },
      {
        onSuccess: () => toast('success', 'Escaneo subido; se procesará con IA'),
        onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo subir el escaneo')),
      },
    );
    event.target.value = '';
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end gap-2">
        <SelectField
          label="Asignar examen técnico"
          placeholder="Selecciona…"
          options={(exams ?? []).map((e) => ({ value: e.id, label: e.title }))}
          value={examId}
          onChange={(event) => setExamId(event.target.value)}
        />
        <Button
          size="sm"
          disabled={!examId}
          loading={assign.isPending}
          onClick={() =>
            assign.mutate(
              { exam_id: examId, expires_in_days: 7 },
              {
                onSuccess: () => {
                  setExamId('');
                  toast('success', 'Examen asignado; enlace generado');
                },
                onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo asignar el examen')),
              },
            )
          }
        >
          Asignar
        </Button>
      </div>

      {isLoading && <Skeleton className="h-16 w-full" />}
      {results && results.length === 0 && <p className="text-sm text-slate-500">Sin exámenes asignados.</p>}
      {results && results.length > 0 && (
        <ul className="space-y-2">
          {results.map((result) => (
            <li
              key={result.id}
              className="flex items-center justify-between rounded-md border border-slate-200 bg-white p-3 text-sm"
            >
              <div>
                <p className="font-medium text-slate-800">{result.exam_title}</p>
                <p className="text-xs text-slate-500">
                  {result.score != null ? `Puntaje: ${result.score}` : 'Sin calificar'} ·{' '}
                  {formatDateTime(result.graded_at ?? result.submitted_at ?? result.created_at)}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Badge tone={EXAM_RESULT_STATUS_TONES[result.status]}>
                  {EXAM_RESULT_STATUS_LABELS[result.status]}
                </Badge>
                {result.grading_detail && result.grading_detail.length > 0 && (
                  <Button size="sm" variant="ghost" onClick={() => setGradingResult(result)}>
                    <FileText className="h-4 w-4" aria-hidden />
                  </Button>
                )}
                {(result.status === 'pending' || result.status === 'submitted') && (
                  <Button
                    size="sm"
                    variant="ghost"
                    loading={uploadScan.isPending}
                    onClick={() => {
                      scanTargetRef.current = result.id;
                      scanInputRef.current?.click();
                    }}
                  >
                    <Upload className="h-4 w-4" aria-hidden />
                  </Button>
                )}
                {result.status === 'pending' && (
                  <Button size="sm" variant="ghost" loading={cancel.isPending} onClick={() => cancel.mutate(result.id)}>
                    Cancelar
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
      <input ref={scanInputRef} type="file" accept="image/*,.pdf" className="hidden" onChange={onScanFileChange} />
      <GradingDetailModal result={gradingResult} onClose={() => setGradingResult(null)} />
    </div>
  );
}

export function EvaluationsTab({ candidate }: { candidate: CandidateRead }) {
  return (
    <div className="space-y-6">
      <section className="rounded-lg border border-slate-200 bg-white p-5">
        <h3 className="mb-3 text-sm font-semibold text-slate-700">Pruebas psicométricas</h3>
        <PsychometricSection candidate={candidate} />
      </section>
      <section className="rounded-lg border border-slate-200 bg-white p-5">
        <h3 className="mb-3 text-sm font-semibold text-slate-700">Exámenes técnicos</h3>
        <TechnicalExamSection candidate={candidate} />
      </section>
    </div>
  );
}
