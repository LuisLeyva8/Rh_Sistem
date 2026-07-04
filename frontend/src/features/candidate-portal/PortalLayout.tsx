import type { ReactNode } from 'react';

/**
 * Layout del Portal del Candidato: sin sidebar ni Keycloak, mobile-first.
 * El candidato llega por enlace seguro con token de un solo uso.
 */
export function PortalLayout({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col bg-slate-100">
      <header className="bg-white px-4 py-3 shadow-sm">
        <span className="text-lg font-bold text-slate-800">
          RH<span className="text-indigo-500">·</span>Connect
        </span>
      </header>
      <main className="mx-auto w-full max-w-xl flex-1 p-4">{children}</main>
      <footer className="px-4 py-3 text-center text-xs text-slate-400">
        Proceso de reclutamiento seguro · RH-Connect
      </footer>
    </div>
  );
}
