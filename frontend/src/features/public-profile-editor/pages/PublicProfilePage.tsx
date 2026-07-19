import { Laptop, Smartphone, Tablet } from 'lucide-react';
import { useEffect, useState } from 'react';
import { apiErrorMessage } from '../../../api/client';
import { Button } from '../../../shared/components/Button';
import { TextAreaField, TextField } from '../../../shared/components/FormField';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Skeleton } from '../../../shared/components/Skeleton';
import { useToast } from '../../../shared/components/Toast';
import { ProfileBlocksRenderer } from '../../public-site/components/ProfileBlocksRenderer';
import { normalizeBlocks, type ProfileBlock, type ProfileMode } from '../../public-site/types';
import { BuilderCanvas } from '../components/BuilderCanvas';
import { useCompanyProfile, useUpdateCompanyProfile } from '../hooks/useCompanyProfile';

const PREVIEW_WIDTHS: Record<'desktop' | 'tablet' | 'mobile', string> = {
  desktop: 'w-full',
  tablet: 'w-[768px] max-w-full',
  mobile: 'w-[375px] max-w-full',
};

interface Draft {
  slug: string;
  is_published: boolean;
  accepts_public_applications: boolean;
  mode: ProfileMode;
  html_content: string;
  blocks: ProfileBlock[];
}

export function PublicProfilePage() {
  const { data: profile, isLoading } = useCompanyProfile();
  const update = useUpdateCompanyProfile();
  const { toast } = useToast();
  const [draft, setDraft] = useState<Draft | null>(null);
  const [previewWidth, setPreviewWidth] = useState<'desktop' | 'tablet' | 'mobile'>('desktop');

  useEffect(() => {
    if (!profile) return;
    setDraft({
      slug: profile.slug,
      is_published: profile.is_published,
      accepts_public_applications: profile.accepts_public_applications,
      mode: profile.mode,
      html_content: profile.html_content ?? '',
      blocks: normalizeBlocks(profile.blocks),
    });
  }, [profile]);

  if (isLoading || !draft) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-1/3" />
        <Skeleton className="h-96 w-full" />
      </div>
    );
  }

  function save() {
    if (!draft) return;
    update.mutate(
      {
        slug: draft.slug,
        is_published: draft.is_published,
        accepts_public_applications: draft.accepts_public_applications,
        mode: draft.mode,
        html_content: draft.mode === 'html' ? draft.html_content : null,
        blocks: draft.mode === 'builder' ? draft.blocks : [],
      },
      {
        onSuccess: () => toast('success', 'Perfil público guardado'),
        onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo guardar el perfil')),
      },
    );
  }

  return (
    <div>
      <PageHeader
        title="Perfil público de empresa"
        description="Cómo te ven los candidatos en /empresas y en la bolsa de trabajo pública"
        actions={
          <Button loading={update.isPending} onClick={save}>
            Guardar cambios
          </Button>
        }
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="space-y-4">
          <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] p-5">
            <div className="grid gap-3 sm:grid-cols-2">
              <TextField
                label="URL pública (slug)"
                value={draft.slug}
                onChange={(e) => setDraft({ ...draft, slug: e.target.value })}
              />
              <div className="flex flex-col justify-end gap-2 text-sm">
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={draft.is_published}
                    onChange={(e) => setDraft({ ...draft, is_published: e.target.checked })}
                  />
                  Mostrar mi empresa públicamente
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={draft.accepts_public_applications}
                    onChange={(e) =>
                      setDraft({ ...draft, accepts_public_applications: e.target.checked })
                    }
                  />
                  Aceptar postulaciones desde la bolsa pública
                </label>
              </div>
            </div>
            <p className="mt-2 text-xs text-slate-500">
              Página pública: <span className="font-mono">/empresas/{draft.slug}</span>. Si
              desactivas "mostrar mi empresa", tus vacantes públicas seguirán apareciendo pero sin
              revelar el nombre de la empresa.
            </p>
          </section>

          <section className="rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] p-5">
            <div className="mb-3 flex gap-2">
              <button
                type="button"
                onClick={() => setDraft({ ...draft, mode: 'builder' })}
                className={`rounded-lg px-3 py-1.5 text-sm font-medium ${draft.mode === 'builder' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600'}`}
              >
                Editor visual (arrastrar bloques)
              </button>
              <button
                type="button"
                onClick={() => setDraft({ ...draft, mode: 'html' })}
                className={`rounded-lg px-3 py-1.5 text-sm font-medium ${draft.mode === 'html' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600'}`}
              >
                HTML personalizado
              </button>
            </div>

            {draft.mode === 'builder' ? (
              <BuilderCanvas
                blocks={draft.blocks}
                onChange={(blocks) => setDraft({ ...draft, blocks })}
              />
            ) : (
              <TextAreaField
                label="HTML"
                rows={16}
                value={draft.html_content}
                onChange={(e) => setDraft({ ...draft, html_content: e.target.value })}
                className="font-mono text-xs"
              />
            )}
            {draft.mode === 'html' && (
              <p className="mt-2 text-xs text-slate-500">
                Se sanitiza al guardar: se eliminan scripts, estilos embebidos peligrosos y
                atributos "on*". Solo etiquetas de contenido básico (texto, imágenes, enlaces,
                tablas).
              </p>
            )}
          </section>
        </div>

        <div>
          <div className="mb-2 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-700">Vista previa</h2>
            <div className="flex gap-1">
              {(
                [
                  ['desktop', Laptop],
                  ['tablet', Tablet],
                  ['mobile', Smartphone],
                ] as const
              ).map(([size, Icon]) => (
                <button
                  key={size}
                  type="button"
                  onClick={() => setPreviewWidth(size)}
                  className={`rounded-md p-1.5 ${previewWidth === size ? 'bg-indigo-100 text-indigo-600' : 'text-slate-400 hover:bg-slate-100'}`}
                  aria-label={`Vista ${size}`}
                >
                  <Icon className="h-4 w-4" />
                </button>
              ))}
            </div>
          </div>
          <div className="flex justify-center rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className={`${PREVIEW_WIDTHS[previewWidth]} rounded-lg bg-white p-6 shadow-sm`}>
              {draft.mode === 'html' ? (
                // Preview sin sanitizar: solo se renderiza en el navegador del
                // propio tenant_admin mientras edita (self-XSS máximo, sin
                // impacto en terceros); el guardado real sí sanitiza.
                <div dangerouslySetInnerHTML={{ __html: draft.html_content }} />
              ) : (
                <ProfileBlocksRenderer blocks={draft.blocks} />
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
