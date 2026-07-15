import { useEffect, type ReactNode } from 'react';
import { useAppearance } from '../../features/appearance/hooks/useAppearance';
import { contrastInk } from '../utils/color';
import { TEXT_SIZE_PX } from '../utils/labels';

const DEFAULT_PRIMARY_COLOR = '#4F46E5';
const DEFAULT_SECONDARY_COLOR = '#0EA5E9';

/** Aplica override si el tenant lo definió; si no, limpia para que el default
 * de theme.css (`:root`) siga cascadeando. */
function setOrClear(root: HTMLElement, prop: string, value: string | null | undefined): void {
  if (value) root.style.setProperty(prop, value);
  else root.style.removeProperty(prop);
}

/** Aplica color + estilo visual + tamaño del tenant a `<html>`: theme.css hace
 * el resto vía `[data-theme]` + `--rc-accent*`. Sin tenant (login, /forbidden)
 * no hace nada. */
export function ApplyTenantTheme({ children }: { children: ReactNode }) {
  const { data } = useAppearance();

  useEffect(() => {
    const root = document.documentElement;
    if (!data) return;
    const primary = data.primary_color ?? DEFAULT_PRIMARY_COLOR;
    root.dataset.theme = data.theme_style;
    root.style.setProperty('--rc-accent', primary);
    root.style.setProperty('--rc-accent-2', data.secondary_color ?? DEFAULT_SECONDARY_COLOR);
    root.style.setProperty('--rc-accent-ink', contrastInk(primary));
    root.style.setProperty('--rc-button-ink', data.button_text_color ?? contrastInk(primary));
    setOrClear(root, '--rc-title-color', data.title_color);
    setOrClear(root, '--rc-subtitle-color', data.subtitle_color);
    setOrClear(root, '--rc-input-text', data.input_text_color);
    setOrClear(root, '--rc-nav-bg', data.nav_bg_color);
    if (data.nav_text_color) root.style.setProperty('--rc-nav-text', data.nav_text_color);
    else if (data.nav_bg_color) root.style.setProperty('--rc-nav-text', contrastInk(data.nav_bg_color));
    else root.style.removeProperty('--rc-nav-text');
    root.style.fontSize = TEXT_SIZE_PX[data.text_size];
    return () => {
      delete root.dataset.theme;
      root.style.removeProperty('--rc-accent');
      root.style.removeProperty('--rc-accent-2');
      root.style.removeProperty('--rc-accent-ink');
      root.style.removeProperty('--rc-button-ink');
      root.style.removeProperty('--rc-title-color');
      root.style.removeProperty('--rc-subtitle-color');
      root.style.removeProperty('--rc-input-text');
      root.style.removeProperty('--rc-nav-bg');
      root.style.removeProperty('--rc-nav-text');
      root.style.fontSize = '';
    };
  }, [data]);

  return <>{children}</>;
}
