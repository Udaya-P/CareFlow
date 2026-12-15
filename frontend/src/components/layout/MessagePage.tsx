import type { ReactNode } from 'react'

interface Props {
  title: string
  children: ReactNode
  action?: ReactNode
}

export default function MessagePage({ title, children, action }: Props) {
  return (
    <div className="mx-auto max-w-lg px-4 py-20 text-center">
      <title>{`${title} · CareFlow`}</title>
      <h1 className="text-3xl font-semibold">{title}</h1>
      <p className="mt-3 text-slate-600">{children}</p>
      {action && <div className="mt-8">{action}</div>}
    </div>
  )
}
