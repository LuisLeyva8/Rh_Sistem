import { LogOut, Menu, X } from 'lucide-react';
import { useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import { useAuth, useCurrentUser } from '../../auth/AuthContext';
import { ROLE_LABELS } from '../../auth/roles';
import { IdleTimeoutOverlay } from './IdleTimeoutOverlay';
import { NAV_ITEMS } from './nav';
import { SessionExpiredOverlay } from './SessionExpiredOverlay';

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const { role, name, email } = useCurrentUser();
  const { logout } = useAuth();

  const items = NAV_ITEMS.filter((item) => role !== null && item.roles.includes(role));

  return (
    <div className="flex h-full flex-col">
      <div className="flex h-14 items-center gap-2 border-b border-white/10 px-4">
        <img src="/logo.png" alt="RH-Talent.net" className="h-8 w-8" />
        <span className="text-lg font-bold text-[var(--rc-nav-text)]">
          RH<span style={{ color: 'var(--rc-accent)' }}>·</span>Talent.net
        </span>
      </div>

      <nav className="flex-1 space-y-0.5 overflow-y-auto p-2">
        {items.map(({ label, path, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            onClick={onNavigate}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-[var(--rc-radius)] px-3 py-2 text-sm font-medium transition-colors ${
                isActive
                  ? '[background:var(--rc-nav-active-bg)] text-[var(--rc-nav-active-ink)]'
                  : 'text-[var(--rc-nav-text)] hover:bg-white/10'
              }`
            }
          >
            <Icon className="h-4 w-4 shrink-0" aria-hidden />
            {label}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-white/10 p-3">
        <p className="truncate text-sm font-medium text-[var(--rc-nav-text)]">{name}</p>
        <p className="truncate text-xs text-[var(--rc-nav-text)] opacity-70">{email}</p>
        {role && (
          <p className="mt-0.5 text-xs" style={{ color: 'var(--rc-accent-2)' }}>
            {ROLE_LABELS[role]}
          </p>
        )}
        <button
          onClick={logout}
          className="mt-2 flex w-full items-center gap-2 rounded-[var(--rc-radius)] px-2 py-1.5 text-sm text-[var(--rc-nav-text)] hover:bg-white/10"
        >
          <LogOut className="h-4 w-4" aria-hidden />
          Cerrar sesión
        </button>
      </div>
    </div>
  );
}

/** Layout interno: sidebar dinámico por rol + contenido. Portal NO usa este shell. */
export function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="min-h-screen bg-slate-100">
      {/* Sidebar fijo en desktop */}
      <aside className="fixed inset-y-0 left-0 hidden w-60 [background:var(--rc-nav-bg)] backdrop-blur-[var(--rc-blur)] lg:block">
        <Sidebar />
      </aside>

      {/* Sidebar como drawer en tablet/móvil */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-slate-900/50" onClick={() => setMobileOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-60 [background:var(--rc-nav-bg)] backdrop-blur-[var(--rc-blur)]">
            <button
              onClick={() => setMobileOpen(false)}
              className="absolute top-3 right-3 text-slate-400 hover:text-white"
              aria-label="Cerrar menú"
            >
              <X className="h-5 w-5" />
            </button>
            <Sidebar onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      )}

      <div className="lg:pl-60">
        <header className="flex h-14 items-center gap-3 border-b border-slate-200 [background:var(--rc-surface-bg)] px-4 lg:hidden">
          <button
            onClick={() => setMobileOpen(true)}
            className="text-slate-600 hover:text-slate-800"
            aria-label="Abrir menú"
          >
            <Menu className="h-5 w-5" />
          </button>
          <img src="/logo.png" alt="RH-Talent.net" className="h-7 w-7" />
          <span className="font-bold text-slate-800">RH·Talent.net</span>
        </header>

        <main className="p-4 lg:p-6">
          <Outlet />
        </main>
      </div>

      <SessionExpiredOverlay />
      <IdleTimeoutOverlay />
    </div>
  );
}
