import { useEffect, type CSSProperties, type ReactNode } from 'react';
import { getPortalSession } from '../../api/portalClient';
import { contrastInk } from '../../shared/utils/color';
import { TEXT_SIZE_PX } from '../../shared/utils/labels';

const DEFAULT_PRIMARY_COLOR = '#4F46E5';
const DEFAULT_SECONDARY_COLOR = '#0EA5E9';

/**
 * Layout del Portal del Candidato: sin sidebar ni Keycloak, mobile-first.
 * El candidato llega por enlace seguro con token de un solo uso.
 *
 * `data-theme`/`--rc-accent*` se aplican en este contenedor (no en
 * `documentElement`) para no tocar el resto del documento si hubiera otra
 * pestaña de la app abierta. El tamaño de texto es la excepción: los rem de
 * Tailwind son siempre relativos a `<html>`, así que ese sí va a documentElement.
 */
export function PortalLayout({ children }: { children: ReactNode }) {
  const session = getPortalSession();

  useEffect(() => {
    const root = document.documentElement;
    root.style.fontSize = TEXT_SIZE_PX[session?.textSize ?? 'medium'];
    return () => {
      root.style.fontSize = '';
    };
  }, [session?.textSize]);

  const primary = session?.primaryColor ?? DEFAULT_PRIMARY_COLOR;

  return (
    <div
      data-theme={session?.themeStyle ?? 'minimalism'}
      style={
        {
          '--rc-accent': primary,
          '--rc-accent-2': session?.secondaryColor ?? DEFAULT_SECONDARY_COLOR,
          '--rc-accent-ink': contrastInk(primary),
          '--rc-button-ink': session?.buttonTextColor ?? contrastInk(primary),
          ...(session?.titleColor ? { '--rc-title-color': session.titleColor } : {}),
          ...(session?.subtitleColor ? { '--rc-subtitle-color': session.subtitleColor } : {}),
          ...(session?.inputTextColor ? { '--rc-input-text': session.inputTextColor } : {}),
        } as CSSProperties
      }
      className="flex min-h-screen flex-col bg-slate-100"
    >
      <header className="flex items-center gap-2 [background:var(--rc-surface-bg)] px-4 py-3 shadow-[var(--rc-shadow-sm)] backdrop-blur-[var(--rc-blur)]">
        <img src="/logo.png" alt="RH-Talent.net" className="h-8 w-8" />
        <span className="text-lg font-bold text-slate-800">
          RH<span style={{ color: 'var(--rc-accent)' }}>·</span>Talent.net
        </span>
      </header>
      <main className="mx-auto w-full max-w-xl flex-1 p-4">{children}</main>
      <footer className="px-4 py-3 text-center text-xs text-slate-400">
        Proceso de reclutamiento seguro · RH-Talent.net
      </footer>
    </div>
  );
}
