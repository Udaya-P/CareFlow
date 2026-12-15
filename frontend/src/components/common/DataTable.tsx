import type { ReactNode } from 'react'

export interface Column<T> {
  header: string
  cell: (row: T) => ReactNode
}

interface Props<T> {
  caption: string
  columns: Column<T>[]
  rows: T[]
  rowKey: (row: T) => string
}

/**
 * A table that becomes a list of cards on small screens. The roles are repeated
 * because browsers drop table semantics when the display value changes.
 */
export default function DataTable<T>({ caption, columns, rows, rowKey }: Props<T>) {
  return (
    <table role="table" className="block w-full text-left lg:table">
      <caption className="sr-only">{caption}</caption>
      <thead role="rowgroup" className="sr-only lg:not-sr-only lg:table-header-group">
        <tr role="row" className="border-b border-slate-200 text-sm text-slate-600">
          {columns.map(({ header }) => (
            <th key={header} role="columnheader" scope="col" className="px-3 py-2 font-medium">
              {header}
            </th>
          ))}
        </tr>
      </thead>
      <tbody role="rowgroup" className="block space-y-3 lg:table-row-group">
        {rows.map((row) => (
          <tr
            key={rowKey(row)}
            role="row"
            className="block rounded-lg border border-slate-200 p-3 lg:table-row lg:border-0 lg:border-b lg:border-slate-100"
          >
            {columns.map(({ header, cell }) => (
              <td
                key={header}
                role="cell"
                className="grid grid-cols-[7.5rem_1fr] gap-3 py-1.5 lg:table-cell lg:px-3 lg:py-3 lg:align-middle"
              >
                <span aria-hidden className="text-sm text-slate-500 lg:hidden">
                  {header}
                </span>
                <div className="min-w-0 break-words">{cell(row)}</div>
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}
