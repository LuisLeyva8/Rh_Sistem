import { Briefcase, Building2, MapPin, Share2 } from 'lucide-react';
import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useToast } from '../../../shared/components/Toast';
import { formatDate, formatMoney } from '../../../shared/utils/labels';
import {
  CONTRACT_TYPE_LABELS,
  SENIORITY_LABELS,
  WORK_MODE_LABELS,
} from '../../vacancies/types';
import { ApplyModal } from '../components/ApplyModal';
import { usePublicJob } from '../hooks/usePublicJobs';
import { PublicLayout } from '../PublicLayout';

export function JobDetailPage() {
  const { vacancyId = '' } = useParams();
  const { data: job, isLoading, isError } = usePublicJob(vacancyId);
  const [applying, setApplying] = useState(false);
  const { toast } = useToast();

  const handleShare = async () => {
    const url = window.location.href;
    try {
      await navigator.clipboard.writeText(url);
      toast('success', 'Enlace copiado al portapapeles');
    } catch {
      toast('error', 'No se pudo copiar el enlace');
    }
  };

  return (
    <PublicLayout>
      <div className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
        {isLoading && <div className="h-64 animate-pulse rounded-xl bg-slate-100" />}
        {isError && (
          <p className="text-center text-slate-500">
            No encontramos esta vacante. Puede que ya no esté disponible.
          </p>
        )}
        {job && (
          <>
            <Link to="/empleos" className="text-sm text-indigo-600 hover:underline">
              ← Volver a la bolsa de trabajo
            </Link>

            <div className="mt-4 flex items-start justify-between gap-4">
              <div>
                <h1 className="text-2xl font-bold text-slate-900">{job.title}</h1>
                <p className="mt-1 flex items-center gap-1.5 text-slate-600">
                  <Building2 className="h-4 w-4" aria-hidden />
                  {job.company ? (
                    <Link to={`/empresas/${job.company.slug}`} className="hover:underline">
                      {job.company.name}
                    </Link>
                  ) : (
                    'Empresa confidencial'
                  )}
                </p>
              </div>
              {job.company?.logo_url && (
                <img
                  src={job.company.logo_url}
                  alt={job.company.name}
                  className="h-14 w-14 rounded-lg object-contain"
                />
              )}
            </div>

            <div className="mt-4 flex flex-wrap gap-2 text-sm text-slate-600">
              {job.location && (
                <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-3 py-1">
                  <MapPin className="h-4 w-4" aria-hidden />
                  {job.location}
                </span>
              )}
              <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-3 py-1">
                <Briefcase className="h-4 w-4" aria-hidden />
                {WORK_MODE_LABELS[job.work_mode]}
              </span>
              <span className="rounded-full bg-slate-100 px-3 py-1">
                {CONTRACT_TYPE_LABELS[job.contract_type]}
              </span>
              <span className="rounded-full bg-slate-100 px-3 py-1">
                {SENIORITY_LABELS[job.seniority]}
              </span>
            </div>

            <p className="mt-4 text-lg font-semibold text-slate-800">
              {job.salary_min || job.salary_max
                ? `${formatMoney(job.salary_min, job.currency)} – ${formatMoney(job.salary_max, job.currency)}`
                : 'Salario a convenir'}
            </p>
            <p className="text-xs text-slate-400">Publicada {formatDate(job.created_at)}</p>

            <div className="mt-6 flex items-center gap-3">
              <button
                type="button"
                onClick={() => setApplying(true)}
                className="rounded-lg bg-indigo-600 px-6 py-3 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700"
              >
                Postularme
              </button>
              <button
                type="button"
                onClick={handleShare}
                title="Copiar enlace de la vacante"
                className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50"
              >
                <Share2 className="h-4 w-4" aria-hidden />
                Compartir
              </button>
            </div>

            <div className="mt-8 space-y-6">
              <div>
                <h2 className="font-semibold text-slate-900">Descripción</h2>
                <p className="mt-2 whitespace-pre-line text-slate-700">{job.description}</p>
              </div>
              {job.requirements && (
                <div>
                  <h2 className="font-semibold text-slate-900">Requisitos</h2>
                  <p className="mt-2 whitespace-pre-line text-slate-700">{job.requirements}</p>
                </div>
              )}
            </div>
          </>
        )}
      </div>

      {job && applying && (
        <ApplyModal vacancyId={job.id} vacancyTitle={job.title} onClose={() => setApplying(false)} />
      )}
    </PublicLayout>
  );
}
