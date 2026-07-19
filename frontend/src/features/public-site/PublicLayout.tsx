import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';

export function PublicLayout({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col bg-white text-slate-800">
      <header className="border-b border-slate-200 bg-white/80 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
          <Link to="/" className="flex items-center gap-2 text-xl font-bold text-slate-900">
            <img src="/logo.png" alt="" className="h-8 w-8" />
            RH<span className="text-indigo-600">·</span>Talent.net
          </Link>
          <nav className="flex items-center gap-4 text-sm font-medium sm:gap-6">
            <Link to="/" className="hidden text-slate-600 hover:text-slate-900 sm:inline">
              Inicio
            </Link>
            <Link to="/empleos" className="text-slate-600 hover:text-slate-900">
              Buscar empleo
            </Link>
            {/* <a> normal, no <Link>: '/login' vive en el router interno
                (otra instancia de React Router) — un <Link> intentaría
                resolverlo dentro de este router público y daría 404. */}
            <a
              href="/login"
              className="rounded-lg bg-indigo-600 px-3.5 py-2 text-white shadow-sm hover:bg-indigo-700"
            >
              Acceso empresas
            </a>
          </nav>
        </div>
      </header>

      <main className="flex-1">{children}</main>

      <footer className="border-t border-slate-200 bg-slate-50">
        <div className="mx-auto max-w-6xl px-4 py-8 text-sm text-slate-500 sm:px-6">
          <p>© {new Date().getFullYear()} RH·Talent.net — plataforma de reclutamiento.</p>
        </div>
      </footer>
    </div>
  );
}
