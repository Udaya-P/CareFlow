import PageHeader from '../../components/common/PageHeader'
import FilteredAppointments from '../../features/appointments/FilteredAppointments'
import { today } from '../../utils/dates'

export default function DoctorAppointmentsPage() {
  return (
    <>
      <PageHeader title="Appointments" description="Latest times first." />
      <FilteredAppointments
        basePath="/doctor/appointments"
        defaultFrom={today()}
        defaultTo={today()}
      />
    </>
  )
}
