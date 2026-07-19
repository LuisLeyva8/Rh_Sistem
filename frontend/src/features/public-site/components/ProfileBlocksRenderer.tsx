import { GRID_COLS, GRID_MARGIN, GRID_ROW_HEIGHT, normalizeBlocks, type ProfileBlock } from '../types';

function renderBlockContent(block: ProfileBlock) {
  switch (block.type) {
    case 'heading':
      return <h2 className="min-w-0 break-words text-2xl font-bold text-slate-900">{block.content}</h2>;
    case 'paragraph':
      return (
        <p className="min-w-0 [overflow-wrap:anywhere] whitespace-pre-line text-slate-700">
          {block.content}
        </p>
      );
    case 'image':
      return block.content ? (
        <img src={block.content} alt="" className="h-full w-full rounded-lg object-cover" />
      ) : null;
    case 'button':
      return (
        <a
          href={block.href || '#'}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-block max-w-full min-w-0 break-words rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          {block.content}
        </a>
      );
    case 'spacer':
      return null;
    default:
      return null;
  }
}

/**
 * Renderiza los bloques del editor tipo page-builder en una grilla libre de
 * 12 columnas (`layout.x/y/w/h` de cada bloque, mismas unidades que
 * react-grid-layout) — permite bloques en fila, columna o grilla, no solo
 * una lista vertical. Compartido entre la página pública real y el preview
 * del editor, para que ambos se vean siempre igual.
 *
 * `min-w-0`/`overflow-wrap` en cada bloque: sin esto, un texto sin espacios
 * (una URL larga, letras seguidas) fuerza el ancho de la celda de grid más
 * allá de lo asignado y se sale del contenedor — bug real reportado.
 */
export function ProfileBlocksRenderer({ blocks }: { blocks: ProfileBlock[] }) {
  const normalized = normalizeBlocks(blocks);
  return (
    <>
      {/* En pantallas chicas la posición absoluta de columnas ya no tiene
          sentido: cada bloque pasa a ocupar una fila completa, en el orden
          en que fueron creados. !important porque gana a los estilos
          inline de posición que trae cada bloque. */}
      <style>{`
        @media (max-width: 640px) {
          .profile-blocks-grid > * {
            grid-column: 1 / -1 !important;
            grid-row: auto !important;
          }
        }
      `}</style>
      <div
        className="profile-blocks-grid grid"
        style={{
          gridTemplateColumns: `repeat(${GRID_COLS}, 1fr)`,
          gridAutoRows: `${GRID_ROW_HEIGHT}px`,
          gap: `${GRID_MARGIN[1]}px ${GRID_MARGIN[0]}px`,
        }}
      >
        {normalized.map((block) => {
          const content = renderBlockContent(block);
          if (content === null || !block.layout) return null;
          return (
            <div
              key={block.id}
              className="min-w-0"
              style={{
                gridColumn: `${block.layout.x + 1} / span ${block.layout.w}`,
                gridRow: `${block.layout.y + 1} / span ${block.layout.h}`,
              }}
            >
              {content}
            </div>
          );
        })}
      </div>
    </>
  );
}
