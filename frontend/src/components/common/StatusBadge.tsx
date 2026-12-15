import type { AppointmentStatus, QueueStatus } from '../../types/api'

type Status = AppointmentStatus | QueueStatus | 'AVAILABLE' | 'UNAVAILABLE' | 'INACTIVE' | 'FREE'

const tones = {
  neutral: 'bg-slate-100 text-slate-700',
  info: 'bg-sky-100 text-sky-900',
  active: 'bg-teal-100 text-teal-900',
  attention: 'bg-amber-100 text-amber-900',
  ended: 'bg-red-50 text-red-800',
}

const display: Record<Status, { label: string; tone: keyof typeof tones }> = {
  BOOKED: { label: 'Booked', tone: 'info' },
  CONFIRMED: { label: 'Confirmed', tone: 'active' },
  CHECKED_IN: { label: 'Checked in', tone: 'attention' },
  IN_PROGRESS: { label: 'In consultation', tone: 'active' },
  COMPLETED: { label: 'Completed', tone: 'neutral' },
  CANCELLED: { label: 'Cancelled', tone: 'ended' },
  NO_SHOW: { label: 'No-show', tone: 'ended' },
  WAITING: { label: 'Waiting', tone: 'info' },
  CALLED: { label: 'Called', tone: 'attention' },
  IN_CONSULTATION: { label: 'In consultation', tone: 'active' },
  SKIPPED: { label: 'Skipped', tone: 'ended' },
  AVAILABLE: { label: 'Accepting bookings', tone: 'active' },
  UNAVAILABLE: { label: 'Not accepting bookings', tone: 'neutral' },
  INACTIVE: { label: 'Inactive', tone: 'neutral' },
  FREE: { label: 'Free', tone: 'active' },
}

export default function StatusBadge({ status }: { status: Status }) {
  const { label, tone } = display[status]
  return (
    <span
      className={`inline-block rounded-full px-2.5 py-0.5 text-sm font-medium whitespace-nowrap ${tones[tone]}`}
    >
      {label}
    </span>
  )
}
