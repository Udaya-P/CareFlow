import AsyncContent from '../../components/common/AsyncContent'
import Card from '../../components/common/Card'
import EmptyState from '../../components/common/EmptyState'
import LinkButton from '../../components/common/LinkButton'
import PageHeader from '../../components/common/PageHeader'
import StatGrid from '../../components/common/StatGrid'
import TextLink from '../../components/common/TextLink'
import { useCurrentUser } from '../../context/auth'
import { useApi } from '../../hooks/useApi'
import { VISIT_EVENTS, useLiveReload } from '../../hooks/useLiveReload'
import { countAppointments } from '../../services/appointmentService'
import { countQueue, fetchQueue } from '../../services/queueService'
import { formatDate, formatTime, today } from '../../utils/dates'
import { doctorName } from '../../utils/format'

const LIST = '/receptionist/appointments'

async function loadDashboard(signal: AbortSignal) {
  const date = today()
  const day = { date_from: date, date_to: date }
  const [total, toConfirm, checkedIn, waiting, consulting, completed, queue] =
    await Promise.all([
      countAppointments(day, signal),
      countAppointments({ date_from: date, status: 'BOOKED' }, signal),
      countAppointments({ ...day, status: 'CHECKED_IN' }, signal),
      countQueue({ date, status: 'WAITING' }, signal),
      countAppointments({ ...day, status: 'IN_PROGRESS' }, signal),
      countAppointments({ ...day, status: 'COMPLETED' }, signal),
      fetchQueue({ date, status: 'WAITING', page_size: 8 }, signal),
    ])
  return { total, toConfirm, checkedIn, waiting, consulting, completed, queue: queue.results }
}

export default function ReceptionistDashboard() {
  const { profile } = useCurrentUser()
  const dashboard = useApi(`reception-dashboard:${today()}`, loadDashboard)
  useLiveReload(dashboard.reload, VISIT_EVENTS, { delay: 1000 })

  return (
    <>
      <PageHeader
        title={profile?.clinic?.name ?? 'Reception'}
        description={formatDate(today())}
        actions={
          <>
            <LinkButton to="/receptionist/queue" variant="secondary">
              Open queue
            </LinkButton>
            <LinkButton to={LIST}>Today&apos;s appointments</LinkButton>
          </>
        }
      />
      <AsyncContent {...dashboard} onRetry={dashboard.reload}>
        {(data) => (
          <div className="space-y-6">
            <StatGrid
              stats={[
                { label: 'Appointments today', value: data.total, to: LIST },
                {
                  label: 'Waiting for confirmation, from today on',
                  value: data.toConfirm,
                  to: `${LIST}?status=BOOKED&date_to=`,
                },
                {
                  label: 'Checked in today',
                  value: data.checkedIn,
                  to: `${LIST}?status=CHECKED_IN`,
                },
                {
                  label: 'Waiting in the queue',
                  value: data.waiting,
                  to: '/receptionist/queue?status=WAITING',
                },
                {
                  label: 'In consultation',
                  value: data.consulting,
                  to: `${LIST}?status=IN_PROGRESS`,
                },
                {
                  label: 'Completed today',
                  value: data.completed,
                  to: `${LIST}?status=COMPLETED`,
                },
              ]}
            />
            <Card
              title="Waiting now"
              action={<TextLink to="/receptionist/queue">Open queue</TextLink>}
            >
              {data.queue.length === 0 ? (
                <EmptyState title="Nobody is waiting" />
              ) : (
                <ul className="divide-y divide-slate-200">
                  {data.queue.map((entry) => (
                    <li key={entry.id} className="flex items-center gap-4 py-3">
                      <span className="w-10 text-2xl font-semibold text-teal-900 tabular-nums">
                        {entry.token_number}
                      </span>
                      <span>
                        <span className="block font-medium text-slate-900">
                          {entry.patient?.name}
                        </span>
                        <span className="block text-sm text-slate-600">
                          {doctorName(entry.doctor)}, checked in{' '}
                          {formatTime(entry.checked_in_at)}
                        </span>
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        )}
      </AsyncContent>
    </>
  )
}
