import { ChevronRight } from 'lucide-react'
import { Link } from 'react-router'
import StatusBadge from '../../components/common/StatusBadge'
import type { Appointment } from '../../types/api'
import { dateOf, formatDate, formatTime } from '../../utils/dates'
import { doctorName } from '../../utils/format'

interface Props {
  appointments: Appointment[]
  /** For example "/patient/appointments". */
  basePath: string
}

/** Linked appointments. Doctors see the patient's name and patients the doctor's. */
export default function AppointmentList({ appointments, basePath }: Props) {
  return (
    <ul className="divide-y divide-slate-200">
      {appointments.map(({ id, patient, doctor, clinic, department, start_time, status }) => (
        <li key={id}>
          <Link
            to={`${basePath}/${id}`}
            className="-mx-2 flex items-center gap-4 rounded-lg px-2 py-3 hover:bg-slate-50"
          >
            <span className="min-w-0 grow">
              <span className="block font-medium text-slate-900">
                {formatTime(start_time)}, {formatDate(dateOf(start_time))}
              </span>
              <span className="block text-slate-600">
                {patient ? patient.name : `${doctorName(doctor)}, ${department.name}, ${clinic.name}`}
              </span>
            </span>
            <StatusBadge status={status} />
            <ChevronRight aria-hidden className="size-5 shrink-0 text-slate-400" />
          </Link>
        </li>
      ))}
    </ul>
  )
}
