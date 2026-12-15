import AsyncContent from '../../components/common/AsyncContent'
import Card from '../../components/common/Card'
import EmptyState from '../../components/common/EmptyState'
import LinkButton from '../../components/common/LinkButton'
import PageHeader from '../../components/common/PageHeader'
import TextLink from '../../components/common/TextLink'
import { useCurrentUser } from '../../context/auth'
import AppointmentList from '../../features/appointments/AppointmentList'
import { useUpcoming } from '../../features/appointments/useUpcoming'
import PatientQueueTickets from '../../features/queue/PatientQueueTickets'
import { useTodaysTokens } from '../../features/queue/useTodaysTokens'
import RecordList from '../../features/records/RecordList'
import { useApi } from '../../hooks/useApi'
import { COMPLETED_VISIT_EVENTS, useLiveReload } from '../../hooks/useLiveReload'
import { fetchRecords } from '../../services/recordService'

const ACTIVE = ['BOOKED', 'CONFIRMED', 'CHECKED_IN', 'IN_PROGRESS']

export default function PatientDashboard() {
  const user = useCurrentUser()
  const upcoming = useUpcoming()
  const tokens = useTodaysTokens()
  const records = useApi('recent-records', (signal) => fetchRecords({ page_size: 3 }, signal))
  useLiveReload(records.reload, COMPLETED_VISIT_EVENTS, { canPoll: false })

  return (
    <>
      <PageHeader
        title={`Welcome, ${user.first_name || user.username}`}
        actions={<LinkButton to="/patient/doctors">Book an appointment</LinkButton>}
      />
      <div className="space-y-6">
        {tokens.data && tokens.data.length > 0 && (
          <Card title="Today's queue">
            <PatientQueueTickets entries={tokens.data} />
          </Card>
        )}
        <div className="grid items-start gap-6 lg:grid-cols-2">
          <Card
            title="Upcoming appointments"
            action={<TextLink to="/patient/appointments">See all</TextLink>}
          >
            <AsyncContent {...upcoming} onRetry={upcoming.reload} skeletonRows={2}>
              {({ appointments }) => {
                const next = appointments.filter(({ status }) => ACTIVE.includes(status))
                return next.length === 0 ? (
                  <EmptyState title="Nothing booked">
                    Find a doctor and choose a time that suits you.
                  </EmptyState>
                ) : (
                  <AppointmentList
                    appointments={next.slice(0, 4)}
                    basePath="/patient/appointments"
                  />
                )
              }}
            </AsyncContent>
          </Card>
          <Card
            title="Recent visits"
            action={<TextLink to="/patient/records">See all</TextLink>}
          >
            <AsyncContent {...records} onRetry={records.reload} skeletonRows={2}>
              {({ results }) =>
                results.length === 0 ? (
                  <EmptyState title="No completed visits yet">
                    Your medical records will appear here after a visit.
                  </EmptyState>
                ) : (
                  <RecordList records={results} basePath="/patient/records" />
                )
              }
            </AsyncContent>
          </Card>
        </div>
      </div>
    </>
  )
}
