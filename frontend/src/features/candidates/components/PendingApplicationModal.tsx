import { CheckCircle2, Download, XCircle } from 'lucide-react';
import { useState } from 'react';
import { apiErrorMessage } from '../../../api/client';
import { Button } from '../../../shared/components/Button';
import { TextAreaField } from '../../../shared/components/FormField';
import { Modal } from '../../../shared/components/Modal';
import { useToast } from '../../../shared/components/Toast';
import { formatDateTime } from '../../../shared/utils/labels';
import {
  useApproveJobApplication,
  useJobApplicationCvUrl,
  useRejectJobApplication,
  type JobApplicationRead,
} from '../../vacancies/hooks/useJobApplications';

interface Props {
  application: JobApplicationRead | null;
  vacancyTitle: string;
  onClose: () => void;
  /** Se llama tras aprobar, con el id del candidato recién creado. */
  onApproved?: (candidateId: string) => void;
}

/** Info completa de una postulación pública (nombre/correo/teléfono/CV) más
 * aprobar/rechazar, sin tener que entrar a la vacante. */
export function PendingApplicationModal({ application, vacancyTitle, onClose, onApproved }: Props) {
  const { toast } = useToast();
  const approve = useApproveJobApplication();
  const reject = useRejectJobApplication();
  const cvUrl = useJobApplicationCvUrl();
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState('');

  function handleClose() {
    setRejecting(false);
    setReason('');
    onClose();
  }

  return (
    <Modal
      open={Boolean(application)}
      onClose={handleClose}
      title="Postulación pendiente de aprobar"
      footer={
        application?.status === 'pending' ? (
          rejecting ? (
            <>
              <Button variant="secondary" onClick={() => setRejecting(false)}>
                Volver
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
                        handleClose();
                      },
                      onError: (error) =>
                        toast('error', apiErrorMessage(error, 'No se pudo rechazar la postulación')),
                    },
                  );
                }}
              >
                Confirmar rechazo
              </Button>
            </>
          ) : (
            <>
              <Button variant="secondary" onClick={() => setRejecting(true)}>
                <XCircle className="h-4 w-4" aria-hidden />
                Rechazar
              </Button>
              <Button
                loading={approve.isPending}
                onClick={() => {
                  if (!application) return;
                  approve.mutate(application.id, {
                    onSuccess: (data) => {
                      toast('success', 'Postulación aprobada: se creó el candidato');
                      onApproved?.(data.candidate_id);
                      handleClose();
                    },
                    onError: (error) =>
                      toast('error', apiErrorMessage(error, 'No se pudo aprobar la postulación')),
                  });
                }}
              >
                <CheckCircle2 className="h-4 w-4" aria-hidden />
                Aprobar
              </Button>
            </>
          )
        ) : undefined
      }
    >
      {application && (
        <div className="space-y-3 text-sm">
          <div>
            <p className="text-xs font-medium tracking-wide text-slate-500 uppercase">Nombre</p>
            <p className="text-slate-800">{application.full_name}</p>
          </div>
          <div>
            <p className="text-xs font-medium tracking-wide text-slate-500 uppercase">Correo</p>
            <p className="text-slate-800">{application.email}</p>
          </div>
          <div>
            <p className="text-xs font-medium tracking-wide text-slate-500 uppercase">Teléfono</p>
            <p className="text-slate-800">{application.phone ?? '—'}</p>
          </div>
          <div>
            <p className="text-xs font-medium tracking-wide text-slate-500 uppercase">Vacante</p>
            <p className="text-slate-800">{vacancyTitle}</p>
          </div>
          <div>
            <p className="text-xs font-medium tracking-wide text-slate-500 uppercase">Recibida</p>
            <p className="text-slate-800">{formatDateTime(application.created_at)}</p>
          </div>

          <Button
            variant="secondary"
            size="sm"
            loading={cvUrl.isPending}
            onClick={() =>
              cvUrl.mutate(application.id, {
                onSuccess: (url) => window.open(url, '_blank', 'noopener'),
                onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo abrir el CV')),
              })
            }
          >
            <Download className="h-4 w-4" aria-hidden />
            Ver CV ({application.cv_file_name})
          </Button>

          {rejecting && (
            <TextAreaField
              label="Motivo del rechazo (opcional)"
              rows={3}
              value={reason}
              onChange={(event) => setReason(event.target.value)}
            />
          )}
        </div>
      )}
    </Modal>
  );
}
