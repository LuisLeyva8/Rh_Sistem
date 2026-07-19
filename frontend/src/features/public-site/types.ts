import type { ContractType, Seniority, WorkMode } from '../../api/types';

export interface PublicCompanyBlock {
  slug: string;
  name: string;
  logo_url: string | null;
}

export interface PublicVacancySummary {
  id: string;
  title: string;
  area: string | null;
  location: string | null;
  seniority: Seniority;
  contract_type: ContractType;
  work_mode: WorkMode;
  salary_min: string | null;
  salary_max: string | null;
  currency: string;
  created_at: string;
  company: PublicCompanyBlock | null;
}

export interface PublicVacancyRead extends PublicVacancySummary {
  description: string;
  requirements: string | null;
}

export type ProfileMode = 'html' | 'builder';

export type BlockType = 'heading' | 'paragraph' | 'image' | 'button' | 'spacer';

/** Posición/tamaño en una grilla de 12 columnas (mismas unidades que
 * react-grid-layout: x/w en columnas, y/h en "filas" de `GRID_ROW_HEIGHT`
 * px) — permite acomodar bloques en fila, columna o grilla libre, no solo
 * una lista vertical apilada. */
export interface BlockLayout {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface ProfileBlock {
  id: string;
  type: BlockType;
  content: string;
  href?: string;
  /** Ausente en bloques guardados antes de esta versión — ver `normalizeBlocks`. */
  layout?: BlockLayout;
}

export const GRID_COLS = 12;
export const GRID_ROW_HEIGHT = 30;
export const GRID_MARGIN: [number, number] = [10, 10];

const DEFAULT_HEIGHT: Record<BlockType, number> = {
  heading: 2,
  paragraph: 4,
  image: 6,
  button: 2,
  spacer: 1,
};

/** Layout de un bloque nuevo: ancho completo, apilado debajo del más bajo
 * de los bloques existentes (como antes de tener grilla libre). */
export function defaultLayoutFor(type: BlockType, existing: ProfileBlock[]): BlockLayout {
  const y = existing.reduce((max, b) => Math.max(max, (b.layout?.y ?? 0) + (b.layout?.h ?? 3)), 0);
  return { x: 0, y, w: GRID_COLS, h: DEFAULT_HEIGHT[type] };
}

/** Bloques guardados antes de tener layout de grilla libre: se acomodan en
 * una sola columna, uno debajo del otro (comportamiento previo). */
export function normalizeBlocks(blocks: ProfileBlock[]): ProfileBlock[] {
  let y = 0;
  return blocks.map((block) => {
    if (block.layout) return block;
    const h = DEFAULT_HEIGHT[block.type] ?? 3;
    const normalized: ProfileBlock = { ...block, layout: { x: 0, y, w: GRID_COLS, h } };
    y += h;
    return normalized;
  });
}

export interface PublicCompanyRead {
  slug: string;
  name: string;
  logo_url: string | null;
  mode: ProfileMode;
  html_content: string | null;
  blocks: ProfileBlock[];
  open_positions: PublicVacancySummary[];
}

export interface PublicJobFilters {
  page: number;
  size: number;
  category?: string;
  location?: string;
  seniority?: Seniority;
  contract_type?: ContractType;
  work_mode?: WorkMode;
  salary_min?: number;
  salary_max?: number;
  q?: string;
}
