import type { ReactNode } from 'react'

export default function FilterBar({ children }: { children: ReactNode }) {
  return (
    <div
      role="search"
      className="mb-6 grid items-start gap-4 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-2 lg:grid-cols-4"
    >
      {children}
    </div>
  )
}
