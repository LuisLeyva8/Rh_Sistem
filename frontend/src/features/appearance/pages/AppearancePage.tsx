import { useEffect, useState, type CSSProperties } from 'react';
import { Check } from 'lucide-react';
import { Button } from '../../../shared/components/Button';
import { ConfirmDialog } from '../../../shared/components/Modal';
import { PageHeader } from '../../../shared/components/PageHeader';
import { Skeleton } from '../../../shared/components/Skeleton';
import { useToast } from '../../../shared/components/Toast';
import {
  TEXT_SIZE_LABELS,
  TEXT_SIZE_ORDER,
  TEXT_SIZE_PX,
  THEME_STYLE_LABELS,
  THEME_STYLE_ORDER,
} from '../../../shared/utils/labels';
import { contrastInk } from '../../../shared/utils/color';
import { HEX_COLOR_PATTERN, hexColorError } from '../../../shared/utils/validation';
import { apiErrorMessage } from '../../../api/client';
import type { TenantTextSize, TenantThemeStyle } from '../../../api/types';
import { useAppearance, useUpdateAppearance } from '../hooks/useAppearance';

const DEFAULT_PRIMARY_COLOR = '#4F46E5';
const DEFAULT_SECONDARY_COLOR = '#0EA5E9';
const DEFAULT_TITLE_COLOR = '#1e293b';
const DEFAULT_SUBTITLE_COLOR = '#64748b';
const DEFAULT_INPUT_TEXT_COLOR = '#1e293b';
const DEFAULT_THEME_STYLE: TenantThemeStyle = 'minimalism';
const DEFAULT_TEXT_SIZE: TenantTextSize = 'medium';

/** Campo de color opcional: vacío = "automático" (el frontend calcula/usa un
 * default en vez de este override). El botón "Auto" limpia a ese estado. */
function OptionalColorField({
  label,
  value,
  onChange,
  autoPreview,
  hint,
  error,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  autoPreview: string;
  hint: string;
  error?: string;
}) {
  return (
    <div className="flex items-end gap-2">
      <input
        type="color"
        value={HEX_COLOR_PATTERN.test(value) ? value : autoPreview}
        onChange={(event) => onChange(event.target.value)}
        className="h-9 w-10 shrink-0 cursor-pointer rounded border border-slate-200"
      />
      <label className="flex-1 text-sm">
        <span className="mb-1 block font-medium text-slate-700">{label}</span>
        <div className="flex gap-2">
          <input
            value={value}
            onChange={(event) => onChange(event.target.value)}
            placeholder={hint}
            className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
          />
          {value.trim() && (
            <button
              type="button"
              onClick={() => onChange('')}
              className="shrink-0 rounded-md border border-slate-300 px-2 text-xs text-slate-500 hover:bg-slate-50"
            >
              Auto
            </button>
          )}
        </div>
        {error && <span className="mt-1 block text-xs text-red-600">{error}</span>}
      </label>
    </div>
  );
}

/** Preview aislado: los tokens de theme.css son atributo-scoped, así que
 * `data-theme` en este contenedor no afecta al resto de la página. */
function StylePreviewCard({
  style,
  selected,
  onSelect,
}: {
  style: TenantThemeStyle;
  selected: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onSelect}
      data-theme={style}
      className={`relative flex flex-col gap-3 rounded-[var(--rc-radius-lg)] [background:var(--rc-surface-bg)] [border:var(--rc-surface-border)] p-4 text-left shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)] transition-transform hover:scale-[1.02] ${
        selected ? 'ring-2 ring-[var(--rc-accent)] ring-offset-2' : ''
      }`}
    >
      {selected && (
        <span className="absolute top-2 right-2 flex h-5 w-5 items-center justify-center rounded-full bg-emerald-500 text-white">
          <Check className="h-3 w-3" />
        </span>
      )}
      <span className="text-sm font-semibold text-slate-800">{THEME_STYLE_LABELS[style]}</span>
      <span
        className="inline-flex w-fit items-center rounded-[var(--rc-radius)] px-3 py-1.5 text-xs font-medium text-[var(--rc-accent-ink)] [background:var(--rc-accent-bg)] shadow-[var(--rc-shadow-sm)]"
      >
        Botón
      </span>
      <span className="rounded-[var(--rc-radius)] [border:var(--rc-surface-border)] px-2 py-1 text-xs text-slate-500 shadow-[var(--rc-shadow-sm)]">
        Campo de texto
      </span>
    </button>
  );
}

export function AppearancePage() {
  const { data, isLoading } = useAppearance();
  const update = useUpdateAppearance();
  const { toast } = useToast();

  const [style, setStyle] = useState<TenantThemeStyle>('minimalism');
  const [textSize, setTextSize] = useState<TenantTextSize>('medium');
  const [primaryColor, setPrimaryColor] = useState(DEFAULT_PRIMARY_COLOR);
  const [secondaryColor, setSecondaryColor] = useState(DEFAULT_SECONDARY_COLOR);
  const [titleColor, setTitleColor] = useState('');
  const [subtitleColor, setSubtitleColor] = useState('');
  const [buttonTextColor, setButtonTextColor] = useState('');
  const [inputTextColor, setInputTextColor] = useState('');
  const [navBgColor, setNavBgColor] = useState('');
  const [navTextColor, setNavTextColor] = useState('');
  const [resetConfirmOpen, setResetConfirmOpen] = useState(false);

  useEffect(() => {
    if (!data) return;
    setStyle(data.theme_style);
    setTextSize(data.text_size);
    setPrimaryColor(data.primary_color ?? DEFAULT_PRIMARY_COLOR);
    setSecondaryColor(data.secondary_color ?? DEFAULT_SECONDARY_COLOR);
    setTitleColor(data.title_color ?? '');
    setSubtitleColor(data.subtitle_color ?? '');
    setButtonTextColor(data.button_text_color ?? '');
    setInputTextColor(data.input_text_color ?? '');
    setNavBgColor(data.nav_bg_color ?? '');
    setNavTextColor(data.nav_text_color ?? '');
  }, [data]);

  const primaryColorErr = hexColorError(primaryColor, 'Color primario');
  const secondaryColorErr = hexColorError(secondaryColor, 'Color secundario');
  const titleColorErr = hexColorError(titleColor, 'Color de título');
  const subtitleColorErr = hexColorError(subtitleColor, 'Color de subtítulo');
  const buttonTextColorErr = hexColorError(buttonTextColor, 'Color de texto de botón');
  const inputTextColorErr = hexColorError(inputTextColor, 'Color de texto de campo');
  const navBgColorErr = hexColorError(navBgColor, 'Color de fondo del nav');
  const navTextColorErr = hexColorError(navTextColor, 'Color de texto del nav');
  const hasErrors = Boolean(
    primaryColorErr ||
      secondaryColorErr ||
      titleColorErr ||
      subtitleColorErr ||
      buttonTextColorErr ||
      inputTextColorErr ||
      navBgColorErr ||
      navTextColorErr,
  );

  const save = () => {
    if (hasErrors) return;
    update.mutate(
      {
        theme_style: style,
        text_size: textSize,
        primary_color: primaryColor.trim(),
        secondary_color: secondaryColor.trim(),
        title_color: titleColor.trim() || null,
        subtitle_color: subtitleColor.trim() || null,
        button_text_color: buttonTextColor.trim() || null,
        input_text_color: inputTextColor.trim() || null,
        nav_bg_color: navBgColor.trim() || null,
        nav_text_color: navTextColor.trim() || null,
      },
      {
        onSuccess: () => toast('success', 'Apariencia actualizada'),
        onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo guardar la apariencia')),
      },
    );
  };

  const resetToDefaults = () => {
    setStyle(DEFAULT_THEME_STYLE);
    setTextSize(DEFAULT_TEXT_SIZE);
    setPrimaryColor(DEFAULT_PRIMARY_COLOR);
    setSecondaryColor(DEFAULT_SECONDARY_COLOR);
    setTitleColor('');
    setSubtitleColor('');
    setButtonTextColor('');
    setInputTextColor('');
    setNavBgColor('');
    setNavTextColor('');
    update.mutate(
      {
        theme_style: DEFAULT_THEME_STYLE,
        text_size: DEFAULT_TEXT_SIZE,
        primary_color: DEFAULT_PRIMARY_COLOR,
        secondary_color: DEFAULT_SECONDARY_COLOR,
        title_color: null,
        subtitle_color: null,
        button_text_color: null,
        input_text_color: null,
        nav_bg_color: null,
        nav_text_color: null,
      },
      {
        onSuccess: () => toast('success', 'Apariencia restablecida a los valores predeterminados'),
        onError: (error) => toast('error', apiErrorMessage(error, 'No se pudo restablecer la apariencia')),
      },
    );
    setResetConfirmOpen(false);
  };

  if (isLoading) {
    return (
      <div className="space-y-3">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="Apariencia"
        description="Elige los colores y el estilo visual con los que tu equipo y candidatos ven RH·Talent.net."
      />

      <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div className="flex items-end gap-2">
          <input
            type="color"
            value={HEX_COLOR_PATTERN.test(primaryColor) ? primaryColor : DEFAULT_PRIMARY_COLOR}
            onChange={(event) => setPrimaryColor(event.target.value)}
            className="h-9 w-10 shrink-0 cursor-pointer rounded border border-slate-200"
          />
          <label className="flex-1 text-sm">
            <span className="mb-1 block font-medium text-slate-700">Color primario</span>
            <input
              value={primaryColor}
              onChange={(event) => setPrimaryColor(event.target.value)}
              placeholder="#4F46E5"
              className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
            {primaryColorErr && <span className="mt-1 block text-xs text-red-600">{primaryColorErr}</span>}
          </label>
        </div>
        <div className="flex items-end gap-2">
          <input
            type="color"
            value={HEX_COLOR_PATTERN.test(secondaryColor) ? secondaryColor : DEFAULT_SECONDARY_COLOR}
            onChange={(event) => setSecondaryColor(event.target.value)}
            className="h-9 w-10 shrink-0 cursor-pointer rounded border border-slate-200"
          />
          <label className="flex-1 text-sm">
            <span className="mb-1 block font-medium text-slate-700">Color secundario</span>
            <input
              value={secondaryColor}
              onChange={(event) => setSecondaryColor(event.target.value)}
              placeholder="#0EA5E9"
              className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
            {secondaryColorErr && <span className="mt-1 block text-xs text-red-600">{secondaryColorErr}</span>}
          </label>
        </div>
      </div>

      <p className="mb-3 text-sm font-medium text-slate-700">Color de texto</p>
      <p className="mb-3 -mt-2 text-xs text-slate-500">
        Deja "Automático" para que el sistema calcule el color con mejor contraste.
      </p>
      <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2">
        <OptionalColorField
          label="Texto de botón"
          value={buttonTextColor}
          onChange={setButtonTextColor}
          autoPreview={contrastInk(primaryColor)}
          hint="Automático (según contraste)"
          error={buttonTextColorErr}
        />
        <OptionalColorField
          label="Texto de campo"
          value={inputTextColor}
          onChange={setInputTextColor}
          autoPreview={DEFAULT_INPUT_TEXT_COLOR}
          hint={`Automático (${DEFAULT_INPUT_TEXT_COLOR})`}
          error={inputTextColorErr}
        />
        <OptionalColorField
          label="Título"
          value={titleColor}
          onChange={setTitleColor}
          autoPreview={DEFAULT_TITLE_COLOR}
          hint={`Automático (${DEFAULT_TITLE_COLOR})`}
          error={titleColorErr}
        />
        <OptionalColorField
          label="Subtítulo"
          value={subtitleColor}
          onChange={setSubtitleColor}
          autoPreview={DEFAULT_SUBTITLE_COLOR}
          hint={`Automático (${DEFAULT_SUBTITLE_COLOR})`}
          error={subtitleColorErr}
        />
      </div>

      <p className="mb-3 text-sm font-medium text-slate-700">Nav lateral</p>
      <p className="mb-3 -mt-2 text-xs text-slate-500">
        Útil en glassmorfismo/liquid glass: el fondo translúcido puede dejar el texto claro sin contraste.
      </p>
      <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2">
        <OptionalColorField
          label="Fondo del nav"
          value={navBgColor}
          onChange={setNavBgColor}
          autoPreview="#111827"
          hint="Automático (según estilo)"
          error={navBgColorErr}
        />
        <OptionalColorField
          label="Texto del nav"
          value={navTextColor}
          onChange={setNavTextColor}
          autoPreview={contrastInk(navBgColor.trim() || '#111827', '#cbd5e1')}
          hint="Automático (según contraste)"
          error={navTextColorErr}
        />
      </div>

      <p className="mb-3 text-sm font-medium text-slate-700">Estilo visual</p>
      <div
        className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4"
        style={
          {
            '--rc-accent': primaryColor,
            '--rc-accent-2': secondaryColor,
            '--rc-accent-ink': contrastInk(primaryColor),
          } as CSSProperties
        }
      >
        {THEME_STYLE_ORDER.map((option) => (
          <StylePreviewCard key={option} style={option} selected={style === option} onSelect={() => setStyle(option)} />
        ))}
      </div>

      <p className="mb-3 text-sm font-medium text-slate-700">Tamaño de texto</p>
      <div className="mb-6 grid grid-cols-3 gap-4">
        {TEXT_SIZE_ORDER.map((option) => (
          <button
            key={option}
            type="button"
            onClick={() => setTextSize(option)}
            className={`flex flex-col items-center gap-1 rounded-[var(--rc-radius-lg)] border border-slate-200 bg-white p-4 ${
              textSize === option ? 'ring-2 ring-indigo-500 ring-offset-2' : ''
            }`}
          >
            <span className="font-semibold text-slate-800" style={{ fontSize: TEXT_SIZE_PX[option] }}>
              Aa
            </span>
            <span className="text-xs text-slate-500">{TEXT_SIZE_LABELS[option]}</span>
          </button>
        ))}
      </div>

      <div className="flex justify-between border-t border-slate-100 pt-4">
        <Button variant="secondary" onClick={() => setResetConfirmOpen(true)}>
          Restablecer valores predeterminados
        </Button>
        <Button disabled={hasErrors} loading={update.isPending} onClick={save}>
          Guardar
        </Button>
      </div>

      <ConfirmDialog
        open={resetConfirmOpen}
        onClose={() => setResetConfirmOpen(false)}
        onConfirm={resetToDefaults}
        title="Restablecer apariencia"
        message="Esto restaura el estilo, tamaño de texto y todos los colores a los valores predeterminados del sistema. Se guarda de inmediato."
        confirmLabel="Restablecer"
        destructive
        loading={update.isPending}
      />
    </div>
  );
}
