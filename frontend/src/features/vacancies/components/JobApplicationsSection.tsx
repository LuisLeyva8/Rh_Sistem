import { CheckCircle2, Download, XCircle } from 'lucide-react';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiErrorMessage } from '../../../api/client';
import { Badge } from '../../../shared/components/Badge';
import { Button } from '../../../shared/components/Button';
import { TextAreaField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';
import { Skeleton } from '../../../shared/components/Skeleton';
import { useToast } from '../../../shared/components/Toast';
import { formatDateTime } from '../../../shared/utils/labels';
import {
  useApproveJobApplication,
  useJobApplicationCvUrl,
  useJobApplications,
  useRejectJobApplication,
  type JobApplicationRead,
  type JobApplicationStatus,
} from '../hooks/useJobApplications';

const STATUS_LABELS: Record<JobApplicationStatus, string> = {
  pending: 'Pendiente',
  approved: 'Aprobada',
  rejected: 'Rechazada',
};

const STATUS_TONES: Record<JobApplicationStatus, 'amber' | 'green' | 'red'> = {
  pending: 'amber',
  approved: 'green',
  rejected: 'red',
};

function RejectModal({
  application,
  onClose,
}: {
  application: JobApplicationRead | null;
  onClose: () => void;
}) {
  const [reason, setReason] = useState('');
  const reject = useRejectJobApplication();
  const { toast } = useToast();

  return (
    <Modal
      open={Boolean(application)}
      onClose={onClose}
      title="Rechazar postulación"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Cancelar
          </Button>
          <Button
            variant="danger"
            loading={reject.isPending}
            onClick={() => {
              if (!application) return;
              reject.mutate(
                { applicationId: application.id, reason },
                {
                  onSuccess: () => {
                    toast('success', 'Postulación rechazada');
                    setReason('');
                    onClose();
                  },
                  onError: (error) =>
                    toast('error', apiErrorMessage(error, 'No se pudo rechazar la postulación')),
                },
              );
            }}
          >
            Rechazar
          </Button>
        </>
      }
    >
      <p className="mb-3 text-sm text-slate-600">
        {application?.full_name} — el motivo es opcional y solo lo ve tu equipo.
      </p>
      <TextAreaField
        label="Motivo (opcional)"
        rows={3}
        value={reason}
        onChange={(event) => setReason(event.target.value)}
      />
    </Modal>
  );
}

export function JobApplicationsSection({ vacancyId }: { vacancyId: string }) {
  const { data: applications, isLoading } = useJobApplications(vacancyId);
  const approve = useApproveJobApplication();
  const cvUrl = useJobApplicationCvUrl();
  const { toast } = useToast();
  const navigate = useNavigate();
  const [rejecting, setRejecting] = useState<JobApplicationRead | null>(null);

  return (
    <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] p-5">
      <h2 className="mb-3 text-sm font-semibold text-slate-700">
        Postulaciones de la bolsa de trabajo
      </h2>

      {isLoading && <Skeleton className="h-20 w-full" />}
      {applications && applications.length === 0 && (
        <p className="text-sm text-slate-500">
          Aún no hay postulaciones públicas para esta vacante.
        </p>
      )}
      {applications && applications.length > 0 && (
        <ul className="space-y-2">
          {applications.map((application) => (
            <li
              key={application.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--rc-radius)] border border-slate-200 p-3 text-sm"
            >
              <div>
                <div className="flex items-center gap-2">
                  <p className="font-medium text-slate-800">{application.full_name}</p>
                  <Badge tone={STATUS_TONES[application.status]}>
                    {STATUS_LABELS[application.status]}
                  </Badge>
                </div>
                <p className="text-xs text-slate-500">
                  {application.email}
                  {application.phone ? ` · ${application.phone}` : ''} · recibida{' '}
                  {formatDateTime(application.created_at)}
                </p>
                {application.status === 'rejected' && application.rejection_reason && (
                  <p className="mt-1 text-xs text-slate-500">
                    Motivo: {application.rejection_reason}
                  </p>
                )}
              </div>
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="ghost"
                  loading={cvUrl.isPending}
                  onClick={() =>
                    cvUrl.mutate(application.id, {
                      onSuccess: (url) => window.open(url, '_blank', 'noopener'),
                      onError: (error) =>
                        toast('error', apiErrorMessage(error, 'No se pudo abrir el CV')),
                    })
                  }
                >
                  <Download className="h-4 w-4" aria-hidden />
                  CV
                </Button>
                {application.status === 'pending' && (
                  <>
                    <Button
                      size="sm"
                      loading={approve.isPending}
                      onClick={() =>
                        approve.mutate(application.id, {
                          onSuccess: () => toast('success', 'Postulación aprobada: se creó el candidato'),
                          onError: (error) =>
                            toast('error', apiErrorMessage(error, 'No se pudo aprobar la postulación')),
                        })
                      }
                    >
                      <CheckCircle2 className="h-4 w-4" aria-hidden />
                      Aprobar
                    </Button>
                    <Button size="sm" variant="ghost" onClick={() => setRejecting(application)}>
                      <XCircle className="h-4 w-4" aria-hidden />
                      Rechazar
                    </Button>
                  </>
                )}
                {application.status === 'approved' && application.candidate_id && (
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => navigate(`/candidates/${application.candidate_id}`)}
                  >
                    Ver candidato
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}

      <RejectModal application={rejecting} onClose={() => setRejecting(null)} />
    </section>
  );
}
