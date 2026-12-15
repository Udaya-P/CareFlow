import { useSearchParams } from 'react-router'
import AsyncContent from '../../components/common/AsyncContent'
import Card from '../../components/common/Card'
import EmptyState from '../../components/common/EmptyState'
import LinkButton from '../../components/common/LinkButton'
import PageHeader from '../../components/common/PageHeader'
import ViewTabs from '../../components/common/ViewTabs'
import AppointmentList from '../../features/appointments/AppointmentList'
import FilteredAppointments from '../../features/appointments/FilteredAppointments'
import { useUpcoming } from '../../features/appointments/useUpcoming'
import { addDays, today } from '../../utils/dates'

const BASE_PATH = '/patient/appointments'

export default function PatientAppointmentsPage() {
  const [params] = useSearchParams()
  return (
    <>
      <PageHeader
        title="Appointments"
        actions={<LinkButton to="/patient/doctors">Book an appointment</LinkButton>}
      />
      <ViewTabs
        views={[
          ['upcoming', 'Today and upcoming'],
          ['past', 'Past'],
        ]}
      />
      {params.get('view') === 'past' ? (
        <FilteredAppointments basePath={BASE_PATH} defaultTo={addDays(today(), -1)} />
      ) : (
        <UpcomingAppointments />
      )}
    </>
  )
}

function UpcomingAppointments() {
  const upcoming = useUpcoming()
  return (
    <AsyncContent {...upcoming} onRetry={upcoming.reload}>
      {({ appointments, isIncomplete }) =>
        appointments.length === 0 ? (
          <EmptyState title="No upcoming appointments">
            Find a doctor and choose a time that suits you.
          </EmptyState>
        ) : (
          <Card>
            {isIncomplete && (
              <p className="mb-4 rounded-lg bg-amber-50 px-4 py-3 text-amber-950">
                You have more than 100 upcoming appointments. The soonest ones are not shown
                here. Use date filters under Past to find them.
              </p>
            )}
            <AppointmentList appointments={appointments} basePath={BASE_PATH} />
          </Card>
        )
      }
    </AsyncContent>
  )
}
