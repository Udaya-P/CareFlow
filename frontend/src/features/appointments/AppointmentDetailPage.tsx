import { CircleCheck } from 'lucide-react'
import { useLocation, useNavigate, useParams } from 'react-router'
import AsyncContent from '../../components/common/AsyncContent'
import Card from '../../components/common/Card'
import DescriptionList from '../../components/common/DescriptionList'
import LinkButton from '../../components/common/LinkButton'
import PageHeader from '../../components/common/PageHeader'
import StatusBadge from '../../components/common/StatusBadge'
import { useCurrentUser } from '../../context/auth'
import { useApi } from '../../hooks/useApi'
import { APPOINTMENT_EVENTS, useLiveReload } from '../../hooks/useLiveReload'
import { homePaths } from '../../routes/access'
import { fetchAppointment } from '../../services/appointmentService'
import { fetchRecords } from '../../services/recordService'
import { dateOf, formatDate, formatDateTime, formatTimeRange } from '../../utils/dates'
import { doctorName, formatFee } from '../../utils/format'
import AppointmentActions from './AppointmentActions'

/** Used by patients and doctors. Only patients have actions here. */
export default function AppointmentDetailPage() {
  const { id = '' } = useParams()
  const { state } = useLocation()
  const navigate = useNavigate()
  const { role } = useCurrentUser()
  const home = homePaths[role]
  const appointment = useApi(`appointment:${id}`, (signal) => fetchAppointment(id, signal))
  useLiveReload(appointment.reload, APPOINTMENT_EVENTS)
  const isCompleted = appointment.data?.status === 'COMPLETED'
  const record = useApi(isCompleted ? `record-for:${id}` : null, async (signal) => {
    const { results } = await fetchRecords({ appointment: id }, signal)
    return results.at(0) ?? null
  })

  return (
    <>
      <PageHeader title="Appointment" />
      {(state as { justBooked?: boolean } | null)?.justBooked && (
        <div
          role="status"
          className="mb-6 flex gap-3 rounded-xl border border-teal-200 bg-teal-50 p-5 text-teal-950"
        >
          <CircleCheck aria-hidden className="size-6 shrink-0 text-teal-700" />
          <div>
            <p className="font-semibold">Your appointment is booked</p>
            <p>The clinic will confirm it. On the day, check in at reception for a token.</p>
          </div>
        </div>
      )}
      <AsyncContent
        data={appointment.data}
        error={appointment.error}
        onRetry={appointment.reload}
      >
        {(details) => (
          <Card>
            <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
              <div>
                <p className="text-xl font-semibold text-slate-900">
                  {formatDate(dateOf(details.start_time))}
                </p>
                <p className="text-slate-600">
                  {formatTimeRange(details.start_time, details.end_time)}
                </p>
              </div>
              <StatusBadge status={details.status} />
            </div>
            <DescriptionList
              items={[
                ['Patient', details.patient?.name],
                ['Doctor', doctorName(details.doctor)],
                ['Specialization', details.doctor.specialization],
                ['Clinic', details.clinic.name],
                ['Department', details.department.name],
                ['Consultation fee', formatFee(details.consultation_fee)],
                ['Reason for visit', details.reason_for_visit],
                ['Booked on', formatDateTime(details.booked_at)],
                [
                  'Cancelled on',
                  details.cancelled_at && formatDateTime(details.cancelled_at),
                ],
                ['Cancellation reason', details.cancellation_reason],
              ]}
            />
            <div className="mt-6 flex flex-wrap gap-3 empty:hidden">
              {record.data && (
                <LinkButton to={`${home}/records/${record.data.id}`} size="small">
                  View medical record
                </LinkButton>
              )}
              {role === 'DOCTOR' &&
                ['CHECKED_IN', 'IN_PROGRESS'].includes(details.status) && (
                  <LinkButton
                    to={`/doctor/queue?date=${dateOf(details.start_time)}`}
                    size="small"
                  >
                    Open in queue
                  </LinkButton>
                )}
              <AppointmentActions
                appointment={details}
                onChanged={(replacement) => {
                  if (replacement) navigate(`${home}/appointments/${replacement.id}`)
                  else void appointment.reload()
                }}
              />
            </div>
          </Card>
        )}
      </AsyncContent>
    </>
  )
}
