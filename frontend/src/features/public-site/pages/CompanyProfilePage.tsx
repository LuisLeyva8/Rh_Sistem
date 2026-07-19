import { useParams } from 'react-router-dom';
import { JobCard } from '../components/JobCard';
import { ProfileBlocksRenderer } from '../components/ProfileBlocksRenderer';
import { usePublicCompany } from '../hooks/usePublicJobs';
import { PublicLayout } from '../PublicLayout';

export function CompanyProfilePage() {
  const { slug = '' } = useParams();
  const { data: company, isLoading, isError } = usePublicCompany(slug);

  return (
    <PublicLayout>
      <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
        {isLoading && <div className="h-64 animate-pulse rounded-xl bg-slate-100" />}
        {isError && (
          <p className="text-center text-slate-500">Esta página no está disponible.</p>
        )}
        {company && (
          <>
            <div className="mb-8 flex items-center gap-4">
              {company.logo_url && (
                <img
                  src={company.logo_url}
                  alt={company.name}
                  className="h-16 w-16 rounded-lg object-contain"
                />
              )}
              <h1 className="text-2xl font-bold text-slate-900">{company.name}</h1>
            </div>

            {company.mode === 'html' && company.html_content ? (
              // Sanitizado server-side (nh3) antes de guardarse: ver
              // company_profile/service.py::sanitize_html.
              <div
                className="max-w-none text-slate-700 [&_a]:text-indigo-600 [&_a]:underline [&_h1]:text-2xl [&_h1]:font-bold [&_h2]:text-xl [&_h2]:font-bold [&_h2]:text-slate-900 [&_img]:rounded-lg [&_li]:ml-5 [&_li]:list-disc [&_p]:my-3"
                dangerouslySetInnerHTML={{ __html: company.html_content }}
              />
            ) : (
              <ProfileBlocksRenderer blocks={company.blocks} />
            )}

            {company.open_positions.length > 0 && (
              <div className="mt-10">
                <h2 className="mb-4 text-lg font-semibold text-slate-900">
                  Vacantes abiertas en {company.name}
                </h2>
                <div className="grid gap-4 sm:grid-cols-2">
                  {company.open_positions.map((job) => (
                    <JobCard key={job.id} job={job} />
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </PublicLayout>
  );
}
