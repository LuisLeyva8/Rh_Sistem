import { Briefcase, Building2, MapPin } from 'lucide-react';
import { Link } from 'react-router-dom';
import { formatDate, formatMoney } from '../../../shared/utils/labels';
import {
  CONTRACT_TYPE_LABELS,
  SENIORITY_LABELS,
  WORK_MODE_LABELS,
} from '../../vacancies/types';
import type { PublicVacancySummary } from '../types';

export function JobCard({ job }: { job: PublicVacancySummary }) {
  const salary =
    job.salary_min || job.salary_max
      ? `${formatMoney(job.salary_min, job.currency)} – ${formatMoney(job.salary_max, job.currency)}`
      : null;

  return (
    <Link
      to={`/empleos/${job.id}`}
      className="block rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-indigo-300 hover:shadow-md"
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold text-slate-900">{job.title}</h3>
          <p className="mt-1 flex items-center gap-1.5 text-sm text-slate-500">
            <Building2 className="h-4 w-4" aria-hidden />
            {job.company ? job.company.name : 'Empresa confidencial'}
          </p>
        </div>
        {job.company?.logo_url && (
          <img
            src={job.company.logo_url}
            alt={job.company.name}
            className="h-10 w-10 rounded-md object-contain"
          />
        )}
      </div>

      <div className="mt-4 flex flex-wrap gap-2 text-xs text-slate-600">
        {job.location && (
          <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1">
            <MapPin className="h-3.5 w-3.5" aria-hidden />
            {job.location}
          </span>
        )}
        <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1">
          <Briefcase className="h-3.5 w-3.5" aria-hidden />
          {WORK_MODE_LABELS[job.work_mode]}
        </span>
        <span className="rounded-full bg-slate-100 px-2.5 py-1">
          {CONTRACT_TYPE_LABELS[job.contract_type]}
        </span>
        <span className="rounded-full bg-slate-100 px-2.5 py-1">
          {SENIORITY_LABELS[job.seniority]}
        </span>
      </div>

      <div className="mt-3 flex items-center justify-between text-sm">
        <span className="font-medium text-slate-800">{salary ?? 'Salario a convenir'}</span>
        <span className="text-slate-400">Publicada {formatDate(job.created_at)}</span>
      </div>
    </Link>
  );
}
