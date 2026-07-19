import { GripVertical, Trash2, Upload } from 'lucide-react';
import {
  forwardRef,
  type CSSProperties,
  type MouseEventHandler,
  type ReactNode,
  type TouchEventHandler,
} from 'react';
import { apiErrorMessage } from '../../../api/client';
import { TextAreaField, TextField } from '../../../shared/components/FormField';
import type { ProfileBlock } from '../../public-site/types';
import { useUploadProfileImage } from '../hooks/useCompanyProfile';

const TYPE_LABELS: Record<ProfileBlock['type'], string> = {
  heading: 'Título',
  paragraph: 'Párrafo',
  image: 'Imagen',
  button: 'Botón',
  spacer: 'Espaciador',
};

const ALLOWED_IMAGE_TYPES = ['image/png', 'image/jpeg'];

interface Props {
  block: ProfileBlock;
  onChange: (block: ProfileBlock) => void;
  onRemove: () => void;
  // Inyectadas por <ReactGridLayout> (ver README "Custom Child Components"):
  // el grid las clona sobre este componente para poder arrastrarlo/medirlo.
  // `children` es CRÍTICO: ahí llegan las manijas de resize (<span> de
  // react-resizable) — sin renderizarlas no aparecen, aunque el drag/resize
  // esté configurado bien.
  style?: CSSProperties;
  className?: string;
  onMouseDown?: MouseEventHandler;
  onMouseUp?: MouseEventHandler;
  onTouchEnd?: TouchEventHandler;
  children?: ReactNode;
}

/** Un bloque del editor tipo page-builder: arrastra desde el ícono de
 * mover, cambia de tamaño desde las manijas de los bordes (las agrega
 * react-grid-layout alrededor de este componente). */
export const GridBlockItem = forwardRef<HTMLDivElement, Props>(function GridBlockItem(
  { block, onChange, onRemove, style, className, onMouseDown, onMouseUp, onTouchEnd, children },
  ref,
) {
  const uploadImage = useUploadProfileImage();

  function handleFileSelect(file: File | null) {
    if (!file) return;
    if (!ALLOWED_IMAGE_TYPES.includes(file.type)) {
      window.alert('Formato no admitido: sube un PNG o JPEG.');
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      window.alert('La imagen supera el máximo de 5 MB.');
      return;
    }
    uploadImage.mutate(file, {
      onSuccess: (url) => onChange({ ...block, content: url }),
      onError: (error) => window.alert(apiErrorMessage(error, 'No se pudo subir la imagen')),
    });
  }

  return (
    <div
      ref={ref}
      style={style}
      className={`${className ?? ''} flex flex-col overflow-hidden rounded-lg border border-slate-200 bg-white p-2`}
      onMouseDown={onMouseDown}
      onMouseUp={onMouseUp}
      onTouchEnd={onTouchEnd}
    >
      <div className="mb-1.5 flex shrink-0 items-center justify-between">
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            className="block-drag-handle cursor-grab touch-none rounded p-1 text-slate-400 hover:bg-slate-100 active:cursor-grabbing"
            aria-label="Mover bloque"
          >
            <GripVertical className="h-4 w-4" />
          </button>
          <span className="text-[11px] font-medium tracking-wide text-slate-500 uppercase">
            {TYPE_LABELS[block.type]}
          </span>
        </div>
        <button
          type="button"
          onClick={onRemove}
          className="rounded p-1 text-slate-400 hover:bg-red-50 hover:text-red-600"
          aria-label="Eliminar bloque"
        >
          <Trash2 className="h-4 w-4" />
        </button>
      </div>

      <div className="min-h-0 flex-1 overflow-auto">
        {block.type === 'spacer' ? (
          <p className="text-xs text-slate-400">Espacio vacío entre bloques.</p>
        ) : block.type === 'paragraph' ? (
          <TextAreaField
            label=""
            rows={3}
            value={block.content}
            onChange={(e) => onChange({ ...block, content: e.target.value })}
          />
        ) : block.type === 'image' ? (
          <div className="space-y-1.5">
            {block.content && (
              <img src={block.content} alt="" className="h-16 w-full rounded object-cover" />
            )}
            <label className="flex cursor-pointer items-center justify-center gap-1.5 rounded-lg border border-dashed border-slate-300 px-2 py-1.5 text-xs text-slate-500 hover:border-indigo-400 hover:text-indigo-600">
              <Upload className="h-3.5 w-3.5" aria-hidden />
              {uploadImage.isPending ? 'Subiendo…' : 'Subir imagen'}
              <input
                type="file"
                accept="image/png,image/jpeg"
                className="hidden"
                disabled={uploadImage.isPending}
                onChange={(e) => handleFileSelect(e.target.files?.[0] ?? null)}
              />
            </label>
            <TextField
              label=""
              placeholder="…o pega una URL"
              value={block.content}
              onChange={(e) => onChange({ ...block, content: e.target.value })}
            />
          </div>
        ) : block.type === 'button' ? (
          <div className="space-y-1.5">
            <TextField
              label=""
              placeholder="Texto del botón"
              value={block.content}
              onChange={(e) => onChange({ ...block, content: e.target.value })}
            />
            <TextField
              label=""
              placeholder="https://…"
              value={block.href ?? ''}
              onChange={(e) => onChange({ ...block, href: e.target.value })}
            />
          </div>
        ) : (
          <TextField
            label=""
            placeholder="Texto del título"
            value={block.content}
            onChange={(e) => onChange({ ...block, content: e.target.value })}
          />
        )}
      </div>
      {children}
    </div>
  );
});
