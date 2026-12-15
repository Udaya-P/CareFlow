import type { ReactNode } from 'react'

interface Props {
  token: number
  doctor: string
  children?: ReactNode
}

/** A patient's queue token, drawn like the paper ticket a clinic would hand out. */
export default function TokenTicket({ token, doctor, children }: Props) {
  return (
    <div className="flex overflow-hidden rounded-xl border border-teal-200 bg-white">
      <div className="flex min-w-28 flex-col items-center justify-center border-r-2 border-dashed border-teal-300 bg-teal-50 px-5 py-6">
        <span className="text-sm text-teal-900">Token</span>
        <span className="text-5xl font-semibold text-teal-900 tabular-nums">{token}</span>
      </div>
      <div className="min-w-0 grow space-y-2 p-5">
        <p className="font-semibold text-slate-900">{doctor}</p>
        {children}
      </div>
    </div>
  )
}
