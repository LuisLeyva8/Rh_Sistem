import { BarChart3, Bot, ClipboardCheck, ShieldCheck, Users, Workflow } from 'lucide-react';
import { Link } from 'react-router-dom';
import { PublicLayout } from '../PublicLayout';

const FEATURES = [
  {
    icon: Bot,
    title: 'Análisis de CV y match automático.',
    description:
      'Cada candidato se evalúa automáticamente contra el perfil de la vacante: match score y explicación, sin captura manual.',
  },
  {
    icon: Workflow,
    title: 'Workflows a tu medida',
    description:
      'Diseña el proceso de cada vacante por bloques (psicométricos, exámenes, entrevistas) y deja que avance solo.',
  },
  {
    icon: ClipboardCheck,
    title: 'Psicométricos y exámenes técnicos',
    description:
      'Aplica y califica pruebas en línea, con proctoring y detección de rostro/audio para exámenes a distancia.',
  },
  {
    icon: Users,
    title: 'Portal del candidato',
    description:
      'Tus candidatos avanzan por enlace mágico, sin crear cuenta — menos fricción, más postulaciones completas.',
  },
  {
    icon: BarChart3,
    title: 'Dashboard y ranking',
    description: 'Tiempo por etapa, embudo de conversión y ranking de candidatos en un solo lugar.',
  },
  {
    icon: ShieldCheck,
    title: 'Multi-empresa y seguro',
    description:
      'Aislamiento de datos por empresa a nivel de base de datos, auditoría completa y control de acceso por rol.',
  },
];

export function LandingPage() {
  return (
    <PublicLayout>
      <section className="bg-gradient-to-b from-indigo-50 to-white">
        <div className="mx-auto max-w-6xl px-4 py-20 text-center sm:px-6">
          <h1 className="text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl">
            Reclutamiento, de principio a fin
          </h1>
          <p className="mx-auto mt-4 max-w-2xl text-lg text-slate-600">
            RH·Talent.net centraliza vacantes, candidatos, evaluaciones y entrevistas — y publica
            tus vacantes en una bolsa de trabajo pública para recibir postulaciones sin que nadie
            tenga que registrarlas a mano.
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            {/* <a> normal: '/login' vive en el router interno (otra
                instancia de React Router), un <Link> daría 404 aquí. */}
            <a
              href="/login"
              className="rounded-lg bg-indigo-600 px-6 py-3 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700"
            >
              Solicitar acceso para mi empresa
            </a>
            <Link
              to="/empleos"
              className="rounded-lg border border-slate-300 bg-white px-6 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              Buscar empleo
            </Link>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map(({ icon: Icon, title, description }) => (
            <div key={title} className="rounded-xl border border-slate-200 p-6">
              <Icon className="h-8 w-8 text-indigo-600" aria-hidden />
              <h3 className="mt-4 font-semibold text-slate-900">{title}</h3>
              <p className="mt-2 text-sm text-slate-600">{description}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="border-t border-slate-200 bg-slate-50">
        <div className="mx-auto max-w-4xl px-4 py-16 text-center sm:px-6">
          <h2 className="text-2xl font-bold text-slate-900">
            ¿Buscas empleo? Explora vacantes activas ahora mismo
          </h2>
          <p className="mt-2 text-slate-600">
            Sin cuenta, sin registro previo: filtra por categoría, ubicación, experiencia o
            contrato y postúlate en un solo paso.
          </p>
          <Link
            to="/empleos"
            className="mt-6 inline-block rounded-lg bg-slate-900 px-6 py-3 text-sm font-semibold text-white hover:bg-slate-800"
          >
            Ver vacantes disponibles
          </Link>
        </div>
      </section>
    </PublicLayout>
  );
}
