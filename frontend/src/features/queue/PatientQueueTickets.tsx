import StatusBadge from '../../components/common/StatusBadge'
import TokenTicket from '../../components/common/TokenTicket'
import type { QueueEntry } from '../../types/api'
import { formatDate } from '../../utils/dates'
import { doctorName } from '../../utils/format'

function advice({ status, patients_ahead }: QueueEntry) {
  switch (status) {
    case 'WAITING':
      return patients_ahead === 0
        ? 'You are next. Stay near the consultation room.'
        : `Patients ahead of you: ${patients_ahead}`
    case 'CALLED':
      return 'The doctor is ready for you. Please go in.'
    case 'IN_CONSULTATION':
      return 'You are with the doctor.'
    case 'SKIPPED':
      return 'You were not there when called. Speak to reception.'
    case 'COMPLETED':
      return 'This visit is complete. Your medical record is ready.'
  }
}

export default function PatientQueueTickets({ entries }: { entries: QueueEntry[] }) {
  return (
    <ul className="grid gap-4 lg:grid-cols-2">
      {entries.map((entry) => (
        <li key={entry.id}>
          <TokenTicket token={entry.token_number} doctor={doctorName(entry.doctor)}>
            <p className="text-slate-600">
              {entry.clinic.name}, {formatDate(entry.queue_date)}
            </p>
            <StatusBadge status={entry.status} />
            <p role="status" className="text-slate-900">
              {advice(entry)}
            </p>
          </TokenTicket>
        </li>
      ))}
    </ul>
  )
}
