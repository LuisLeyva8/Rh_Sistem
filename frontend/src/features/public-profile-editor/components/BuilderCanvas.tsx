import { Heading, Image, MousePointerClick, Pilcrow, Plus, SeparatorHorizontal } from 'lucide-react';
import type { RefObject } from 'react';
import ReactGridLayout, { noCompactor, useContainerWidth, type Layout } from 'react-grid-layout';
import { defaultLayoutFor, type ProfileBlock } from '../../public-site/types';
import { GridBlockItem } from './GridBlockItem';

const PALETTE: { type: ProfileBlock['type']; label: string; icon: typeof Heading }[] = [
  { type: 'heading', label: 'Título', icon: Heading },
  { type: 'paragraph', label: 'Párrafo', icon: Pilcrow },
  { type: 'image', label: 'Imagen', icon: Image },
  { type: 'button', label: 'Botón', icon: MousePointerClick },
  { type: 'spacer', label: 'Espaciador', icon: SeparatorHorizontal },
];

function newBlock(type: ProfileBlock['type'], existing: ProfileBlock[]): ProfileBlock {
  const id = crypto.randomUUID();
  const layout = defaultLayoutFor(type, existing);
  if (type === 'button') return { id, type, content: 'Conócenos', href: '', layout };
  return { id, type, content: '', layout };
}

interface Props {
  blocks: ProfileBlock[];
  onChange: (blocks: ProfileBlock[]) => void;
}

/** Editor tipo page-builder: arrastra un bloque para moverlo (manija con
 * ícono de mover), o toma cualquier borde/esquina para redimensionarlo
 * (cursores horizontal/vertical/diagonal nativos del navegador) — permite
 * acomodar bloques en fila, columna o grilla libre, no una lista vertical. */
export function BuilderCanvas({ blocks, onChange }: Props) {
  const { width, containerRef, mounted } = useContainerWidth();

  const layout: Layout = blocks
    .filter((b) => b.layout)
    .map((b) => ({ i: b.id, x: b.layout!.x, y: b.layout!.y, w: b.layout!.w, h: b.layout!.h }));

  function handleLayoutChange(next: Layout) {
    const byId = new Map(next.map((item) => [item.i, item]));
    onChange(
      blocks.map((block) => {
        const item = byId.get(block.id);
        if (!item) return block;
        return { ...block, layout: { x: item.x, y: item.y, w: item.w, h: item.h } };
      }),
    );
  }

  return (
    <div>
      <div className="mb-3 flex flex-wrap gap-2">
        {PALETTE.map(({ type, label, icon: Icon }) => (
          <button
            key={type}
            type="button"
            onClick={() => onChange([...blocks, newBlock(type, blocks)])}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 hover:border-indigo-400 hover:text-indigo-600"
          >
            <Plus className="h-3.5 w-3.5" aria-hidden />
            <Icon className="h-3.5 w-3.5" aria-hidden />
            {label}
          </button>
        ))}
      </div>

      {blocks.length === 0 && (
        <p className="rounded-lg border-2 border-dashed border-slate-200 p-6 text-center text-sm text-slate-400">
          Agrega tu primer bloque desde los botones de arriba. Arrástralo para moverlo; toma un
          borde o esquina para cambiar su tamaño.
        </p>
      )}

      {/* react-grid-layout tipa su ref asumiendo React 19 (RefObject<T | null>);
          este proyecto sigue en React 18, de ahí el cast — el valor en
          runtime es idéntico, solo cambia la variante de tipos. */}
      <div ref={containerRef as RefObject<HTMLDivElement>}>
        {mounted && blocks.length > 0 && (
          <ReactGridLayout
            width={width}
            layout={layout}
            gridConfig={{ cols: 12, rowHeight: 30, margin: [10, 10] }}
            dragConfig={{ handle: '.block-drag-handle' }}
            resizeConfig={{ handles: ['s', 'w', 'e', 'n', 'sw', 'nw', 'se', 'ne'] }}
            compactor={noCompactor}
            onLayoutChange={handleLayoutChange}
          >
            {blocks.map((block) => (
              <GridBlockItem
                key={block.id}
                block={block}
                onChange={(updated) =>
                  onChange(blocks.map((b) => (b.id === updated.id ? updated : b)))
                }
                onRemove={() => onChange(blocks.filter((b) => b.id !== block.id))}
              />
            ))}
          </ReactGridLayout>
        )}
      </div>
    </div>
  );
}
