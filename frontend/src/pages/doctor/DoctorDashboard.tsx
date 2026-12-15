import AsyncContent from '../../components/common/AsyncContent'
import Card from '../../components/common/Card'
import EmptyState from '../../components/common/EmptyState'
import LinkButton from '../../components/common/LinkButton'
import PageHeader from '../../components/common/PageHeader'
import StatGrid from '../../components/common/StatGrid'
import StatusBadge from '../../components/common/StatusBadge'
import TextLink from '../../components/common/TextLink'
import TokenTicket from '../../components/common/TokenTicket'
import { useCurrentUser } from '../../context/auth'
import AppointmentList from '../../features/appointments/AppointmentList'
import { useApi } from '../../hooks/useApi'
import { VISIT_EVENTS, useLiveReload } from '../../hooks/useLiveReload'
import { countAppointments, fetchAppointments } from '../../services/appointmentService'
import { countQueue, fetchQueue } from '../../services/queueService'
import { addDays, dateOf, formatDate, today } from '../../utils/dates'

async function loadDashboard(signal: AbortSignal) {
  const date = today()
  const day = { date_from: date, date_to: date }
  const [appointments, upcoming, waiting, completed, called, consulting, unfinished] =
    await Promise.all([
      fetchAppointments({ ...day, page_size: 100 }, signal),
      countAppointments({ date_from: addDays(date, 1), date_to: addDays(date, 7) }, signal),
      countQueue({ date, status: 'WAITING' }, signal),
      countAppointments({ ...day, status: 'COMPLETED' }, signal),
      fetchQueue({ date, status: 'CALLED', page_size: 1 }, signal),
      fetchQueue({ date, status: 'IN_CONSULTATION', page_size: 1 }, signal),
      // Consultations left open on an earlier day can still be completed.
      fetchAppointments(
        { date_to: addDays(date, -1), status: 'IN_PROGRESS', page_size: 5 },
        signal,
      ),
    ])
  return {
    todays: appointments.results.reverse(),
    todaysCount: appointments.count,
    upcoming,
    waiting,
    completed,
    current: consulting.results.at(0) ?? called.results.at(0),
    unfinished: unfinished.results,
  }
}

export default function DoctorDashboard() {
  const user = useCurrentUser()
  const dashboard = useApi(`doctor-dashboard:${today()}`, loadDashboard)
  useLiveReload(dashboard.reload, VISIT_EVENTS, { delay: 1000 })

  return (
    <>
      <PageHeader
        title={`Dr. ${user.first_name} ${user.last_name}`}
        description={`${user.profile?.department?.name}, ${user.profile?.clinic?.name}`}
        actions={
          <>
            <LinkButton to="/doctor/schedule" variant="secondary">
              Manage schedule
            </LinkButton>
            <LinkButton to="/doctor/queue">Open queue</LinkButton>
          </>
        }
      />
      <AsyncContent {...dashboard} onRetry={dashboard.reload}>
        {({ todays, todaysCount, upcoming, waiting, completed, current, unfinished }) => (
          <div className="space-y-6">
            {unfinished.length > 0 && (
              <Card title="Unfinished consultations">
                <p className="mb-2 text-slate-600">
                  These are from earlier days. Open the queue for that day to complete them.
                </p>
                <ul className="space-y-1">
                  {unfinished.map(({ id, patient, start_time }) => (
                    <li key={id}>
                      <TextLink to={`/doctor/queue?date=${dateOf(start_time)}`}>
                        {`${patient?.name}, ${formatDate(dateOf(start_time))}`}
                      </TextLink>
                    </li>
                  ))}
                </ul>
              </Card>
            )}
            {current && (
              <Card title="Current patient">
                <TokenTicket token={current.token_number} doctor={current.patient?.name ?? ''}>
                  <StatusBadge status={current.status} />
                  <p>
                    <TextLink to={`/doctor/consultations/${current.id}`}>
                      {current.status === 'CALLED' ? 'Start consultation' : 'Open consultation'}
                    </TextLink>
                  </p>
                </TokenTicket>
              </Card>
            )}
            <StatGrid
              stats={[
                { label: 'Waiting now', value: waiting, to: '/doctor/queue?status=WAITING' },
                {
                  label: 'Completed today',
                  value: completed,
                  to: '/doctor/appointments?status=COMPLETED',
                },
                {
                  label: 'Appointments in the next 7 days',
                  value: upcoming,
                  to: `/doctor/appointments?date_from=${addDays(today(), 1)}&date_to=${addDays(today(), 7)}`,
                },
              ]}
            />
            <Card title={`Today's appointments (${todaysCount})`}>
              {todays.length === 0 ? (
                <EmptyState title="No appointments today" />
              ) : (
                <AppointmentList appointments={todays} basePath="/doctor/appointments" />
              )}
            </Card>
          </div>
        )}
      </AsyncContent>
    </>
  )
}
