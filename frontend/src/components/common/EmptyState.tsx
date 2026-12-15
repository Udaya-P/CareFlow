import type { ReactNode } from 'react'

interface Props {
  title: string
  children?: ReactNode
  action?: ReactNode
}

export default function EmptyState({ title, children, action }: Props) {
  return (
    <div className="rounded-lg border border-dashed border-slate-300 px-6 py-10 text-center">
      <p className="font-medium text-slate-900">{title}</p>
      {children && <p className="mx-auto mt-1 max-w-prose text-slate-600">{children}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}
