import type { ReactNode } from 'react'
import { Link } from 'react-router'

export interface Stat {
  label: string
  value: ReactNode
  to?: string
}

export default function StatGrid({ stats }: { stats: Stat[] }) {
  return (
    <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-slate-200 bg-white lg:grid-cols-3">
      {stats.map(({ label, value, to }) => (
        <div key={label} className="relative flex flex-col-reverse p-4 ring-1 ring-slate-200 sm:p-5">
          <dt className="text-sm text-slate-600">
            {to ? (
              <Link to={to} className="hover:text-teal-800 hover:underline after:absolute after:inset-0">
                {label}
              </Link>
            ) : (
              label
            )}
          </dt>
          <dd className="text-3xl font-semibold text-slate-900 tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  )
}
