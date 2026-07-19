import type { ReactNode } from 'react';

export interface Column<T> {
  header: string;
  /** Celda: recibe la fila completa. */
  cell: (row: T) => ReactNode;
  /** Clases extra para <td> (alineación, ancho). */
  className?: string;
}

interface TableProps<T> {
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  /** Click en fila (navegar al detalle). */
  onRowClick?: (row: T) => void;
  /** Clases extra por fila (ej. resaltar filas pendientes de otro color). */
  rowClassName?: (row: T) => string;
}

/** Tabla densa de datos; el contenedor scrollea horizontal en pantallas chicas. */
export function Table<T>({ columns, rows, rowKey, onRowClick, rowClassName }: TableProps<T>) {
  return (
    <div className="overflow-x-auto rounded-[var(--rc-radius-lg)] [border:var(--rc-surface-border)] [background:var(--rc-surface-bg)] shadow-[var(--rc-shadow)] backdrop-blur-[var(--rc-blur)]">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-slate-200 [background:color-mix(in_srgb,var(--rc-accent)_6%,transparent)]">
            {columns.map((col) => (
              <th
                key={col.header}
                className="px-4 py-2.5 text-xs font-semibold tracking-wide text-slate-500 uppercase"
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {rows.map((row) => (
            <tr
              key={rowKey(row)}
              onClick={onRowClick ? () => onRowClick(row) : undefined}
              className={`${onRowClick ? 'cursor-pointer hover:[background:color-mix(in_srgb,var(--rc-accent)_8%,transparent)]' : ''} ${rowClassName?.(row) ?? ''}`}
            >
              {columns.map((col) => (
                <td key={col.header} className={`px-4 py-2.5 text-slate-700 ${col.className ?? ''}`}>
                  {col.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
