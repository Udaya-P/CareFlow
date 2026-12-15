import { useLiveStatus } from '../../hooks/useLiveStatus'
import type { LiveStatus } from '../../services/realtime'

const display: Record<LiveStatus, { label: string; dot: string; hint: string }> = {
  live: { label: 'Live', dot: 'bg-teal-600', hint: 'Changes appear automatically.' },
  reconnecting: {
    label: 'Reconnecting',
    dot: 'bg-amber-500',
    hint: 'Pages refresh every 20 seconds until the connection returns.',
  },
  offline: {
    label: 'Offline',
    dot: 'bg-red-600',
    hint: 'What you see may be out of date.',
  },
}

export default function LiveIndicator() {
  const { label, dot, hint } = display[useLiveStatus()]
  return (
    <p
      role="status"
      title={hint}
      className="flex shrink-0 items-center gap-1.5 text-xs text-slate-600"
    >
      <span aria-hidden className={`size-2 rounded-full ${dot}`} />
      <span className="sr-only sm:not-sr-only">{label}</span>
    </p>
  )
}
