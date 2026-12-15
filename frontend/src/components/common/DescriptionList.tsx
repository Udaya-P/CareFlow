import type { ReactNode } from 'react'

/** Label and value pairs. Pairs without a value are left out. */
export default function DescriptionList({ items }: { items: [string, ReactNode][] }) {
  return (
    <dl className="grid gap-x-8 gap-y-4 sm:grid-cols-2">
      {items
        .filter(([, value]) => value !== undefined && value !== null && value !== '')
        .map(([label, value]) => (
          <div key={label}>
            <dt className="text-sm text-slate-500">{label}</dt>
            <dd className="mt-0.5 break-words whitespace-pre-line text-slate-900">{value}</dd>
          </div>
        ))}
    </dl>
  )
}
