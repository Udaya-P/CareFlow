import type { Appointment } from '../../types/api'
import { dateOf, formatDate, formatTimeRange } from '../../utils/dates'
import { doctorName } from '../../utils/format'

/** One appointment in a sentence or two, for dialogs. */
export default function AppointmentSummary({ appointment }: { appointment: Appointment }) {
  const { doctor, clinic, patient, start_time, end_time } = appointment
  return (
    <div className="rounded-lg bg-slate-100 p-4">
      {patient && <p className="font-semibold text-slate-900">{patient.name}</p>}
      <p className="font-medium text-slate-900">
        {formatDate(dateOf(start_time))}, {formatTimeRange(start_time, end_time)}
      </p>
      <p className="text-slate-600">
        {doctorName(doctor)}, {clinic.name}
      </p>
    </div>
  )
}
