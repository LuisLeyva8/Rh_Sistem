import { HEX_COLOR_PATTERN } from './validation';

const DARK_INK = '#1e293b';
const LIGHT_INK = '#ffffff';

function srgbChannelToLinear(value: number): number {
  const c = value / 255;
  return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

/** Luminancia relativa WCAG (0-1): https://www.w3.org/TR/WCAG21/#dfn-relative-luminance */
function relativeLuminance(hex: string): number {
  const r = srgbChannelToLinear(Number.parseInt(hex.slice(1, 3), 16));
  const g = srgbChannelToLinear(Number.parseInt(hex.slice(3, 5), 16));
  const b = srgbChannelToLinear(Number.parseInt(hex.slice(5, 7), 16));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** Ratio de contraste WCAG entre dos colores (1 a 21). */
function contrastRatio(hexA: string, hexB: string): number {
  const lighter = Math.max(relativeLuminance(hexA), relativeLuminance(hexB));
  const darker = Math.min(relativeLuminance(hexA), relativeLuminance(hexB));
  return (lighter + 0.05) / (darker + 0.05);
}

/** Negro o blanco, el que dé más contraste WCAG sobre `hex`. Usado para texto
 * sobre superficies de color arbitrario (botón/nav con el acento del
 * tenant), que puede ser claro u oscuro.
 *
 * Antes usaba una fórmula YIQ con umbral fijo, que subpondera el canal azul
 * (peso 0.114) y elige mal para acentos azul/morado (el caso típico de
 * "color primario" de marca): ver contrastRatio, que sí modela percepción
 * real y nunca puede elegir peor que la fórmula anterior. */
export function contrastInk(hex: string | null | undefined, fallback = LIGHT_INK): string {
  if (!hex || !HEX_COLOR_PATTERN.test(hex)) return fallback;
  return contrastRatio(hex, LIGHT_INK) >= contrastRatio(hex, DARK_INK) ? LIGHT_INK : DARK_INK;
}
