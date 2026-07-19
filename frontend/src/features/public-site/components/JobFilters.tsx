import { Search } from 'lucide-react';
import type { ContractType, Seniority, WorkMode } from '../../../api/types';
import {
  CONTRACT_TYPE_LABELS,
  SENIORITY_LABELS,
  WORK_MODE_LABELS,
  toOptions,
} from '../../vacancies/types';
import type { PublicJobFilters } from '../types';

const SELECT_CLASSES =
  'rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500';

interface Props {
  value: PublicJobFilters;
  onChange: (value: PublicJobFilters) => void;
}

/** Filtros de la bolsa de trabajo: cambia cualquiera resetea a página 1. */
export function JobFilters({ value, onChange }: Props) {
  function set<K extends keyof PublicJobFilters>(key: K, val: PublicJobFilters[K]) {
    onChange({ ...value, [key]: val, page: 1 });
  }

  return (
    <div className="flex flex-wrap gap-2">
      <div className="relative flex-1 basis-64">
        <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" aria-hidden />
        <input
          value={value.q ?? ''}
          onChange={(e) => set('q', e.target.value || undefined)}
          placeholder="Puesto o palabra clave…"
          className={`${SELECT_CLASSES} w-full pl-9`}
        />
      </div>
      <input
        value={value.location ?? ''}
        onChange={(e) => set('location', e.target.value || undefined)}
        placeholder="Ubicación"
        className={`${SELECT_CLASSES} w-40`}
      />
      <input
        value={value.category ?? ''}
        onChange={(e) => set('category', e.target.value || undefined)}
        placeholder="Categoría"
        className={`${SELECT_CLASSES} w-40`}
      />
      <select
        value={value.seniority ?? ''}
        onChange={(e) => set('seniority', (e.target.value || undefined) as Seniority | undefined)}
        className={SELECT_CLASSES}
        aria-label="Experiencia"
      >
        <option value="">Experiencia</option>
        {toOptions(SENIORITY_LABELS).map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
      <select
        value={value.contract_type ?? ''}
        onChange={(e) =>
          set('contract_type', (e.target.value || undefined) as ContractType | undefined)
        }
        className={SELECT_CLASSES}
        aria-label="Tipo de contrato"
      >
        <option value="">Contrato</option>
        {toOptions(CONTRACT_TYPE_LABELS).map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
      <select
        value={value.work_mode ?? ''}
        onChange={(e) => set('work_mode', (e.target.value || undefined) as WorkMode | undefined)}
        className={SELECT_CLASSES}
        aria-label="Modalidad"
      >
        <option value="">Modalidad</option>
        {toOptions(WORK_MODE_LABELS).map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  );
}
