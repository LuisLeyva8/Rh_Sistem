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
}

/** Tabla densa de datos; el contenedor scrollea horizontal en pantallas chicas. */
export function Table<T>({ columns, rows, rowKey, onRowClick }: TableProps<T>) {
  return (
    <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-slate-200 bg-slate-50">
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
              className={onRowClick ? 'cursor-pointer hover:bg-indigo-50/40' : undefined}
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
