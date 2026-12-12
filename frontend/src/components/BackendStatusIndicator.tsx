import { useEffect, useState } from 'react'
import { fetchBackendStatus, type BackendStatus } from '../services/healthService'

const statusDisplay: Record<BackendStatus | 'checking', { label: string; dotClass: string }> = {
  checking: { label: 'Checking connection…', dotClass: 'bg-slate-400' },
  connected: { label: 'Backend connected', dotClass: 'bg-emerald-600' },
  'database-unavailable': {
    label: 'Backend running, database unavailable',
    dotClass: 'bg-amber-500',
  },
  unreachable: { label: 'Backend not reachable', dotClass: 'bg-red-600' },
}

export default function BackendStatusIndicator() {
  const [status, setStatus] = useState<BackendStatus | 'checking'>('checking')

  useEffect(() => {
    let isCurrent = true
    fetchBackendStatus().then((result) => {
      if (isCurrent) setStatus(result)
    })
    return () => {
      isCurrent = false
    }
  }, [])

  const { label, dotClass } = statusDisplay[status]

  return (
    <p role="status" className="flex items-center gap-3 text-slate-800">
      <span aria-hidden="true" className={`size-2.5 shrink-0 rounded-full ${dotClass}`} />
      {label}
    </p>
  )
}
