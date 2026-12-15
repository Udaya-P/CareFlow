import AsyncContent from '../../components/common/AsyncContent'
import Card from '../../components/common/Card'
import DataTable from '../../components/common/DataTable'
import FilterBar from '../../components/common/FilterBar'
import LinkButton from '../../components/common/LinkButton'
import PageHeader from '../../components/common/PageHeader'
import StatGrid from '../../components/common/StatGrid'
import TextLink from '../../components/common/TextLink'
import Input from '../../components/forms/Input'
import { ClinicSelect, DoctorSelect } from '../../features/FilterFields'
import { useApi } from '../../hooks/useApi'
import { useFilters } from '../../hooks/useFilters'
import { VISIT_EVENTS, useLiveReload } from '../../hooks/useLiveReload'
import { countAppointments } from '../../services/appointmentService'
import { fetchClinics, fetchDepartments, fetchDoctors } from '../../services/clinicService'
import { countQueue } from '../../services/queueService'
import { formatDate, today } from '../../utils/dates'

const STATUSES = [
  ['BOOKED', 'Booked'],
  ['CONFIRMED', 'Confirmed'],
  ['CHECKED_IN', 'Checked in'],
  ['IN_PROGRESS', 'In consultation'],
  ['COMPLETED', 'Completed'],
  ['CANCELLED', 'Cancelled'],
  ['NO_SHOW', 'No-show'],
]

/** Each number is the API's own total, so no list has to be loaded to count it. */
const loadClinics = async (date: string, signal: AbortSignal) =>
  Promise.all(
    (await fetchClinics(signal)).map(async ({ id, name }) => {
      const [departments, doctors, appointments, waiting] = await Promise.all([
        fetchDepartments(id, signal),
        fetchDoctors({ clinic: id, page_size: 1 }, signal),
        countAppointments({ clinic: id, date_from: date, date_to: date }, signal),
        countQueue({ clinic: id, date, status: 'WAITING' }, signal),
      ])
      return {
        id,
        name,
        departments: departments.length,
        doctors: doctors.count,
        appointments,
        waiting,
      }
    }),
  )

export default function AdminDashboard() {
  const [filters, setFilters] = useFilters({ date: today(), clinic: '', doctor: '' })
  const date = filters.date || today()
  const { clinic, doctor } = filters
  const clinics = useApi(`admin-clinics:${date}`, (signal) => loadClinics(date, signal))
  const activity = useApi(`admin-activity:${date}:${clinic}:${doctor}`, (signal) =>
    Promise.all(
      STATUSES.map(([status]) =>
        countAppointments({ status, clinic, doctor, date_from: date, date_to: date }, signal),
      ),
    ),
  )
  // These take many requests and hear about every clinic, so wait longer.
  useLiveReload(clinics.reload, VISIT_EVENTS, { delay: 2000 })
  useLiveReload(activity.reload, VISIT_EVENTS, { delay: 2000 })
  const link = (params: Record<string, string>) =>
    `/manage/appointments?${new URLSearchParams({ date_from: date, date_to: date, ...params })}`

  return (
    <>
      <PageHeader
        title="Operations"
        description={formatDate(date)}
        actions={
          <>
            <LinkButton to="/manage/queue" variant="secondary">
              Open queues
            </LinkButton>
            <LinkButton to="/manage/appointments">Open appointments</LinkButton>
          </>
        }
      />
      <FilterBar>
        <Input
          label="Date"
          type="date"
          value={filters.date}
          onChange={(event) => setFilters({ date: event.target.value })}
        />
        <ClinicSelect
          value={clinic}
          onChange={(value) => setFilters({ clinic: value, doctor: '' })}
        />
        <DoctorSelect
          clinic={clinic}
          value={doctor}
          onChange={(value) => setFilters({ doctor: value })}
        />
      </FilterBar>
      <div className="space-y-6">
        <section aria-label="Appointments by status">
          <h2 className="mb-3 text-lg font-semibold">Appointments by status</h2>
          <AsyncContent {...activity} onRetry={activity.reload}>
            {(counts) => (
              <StatGrid
                stats={STATUSES.map(([status, label], index) => ({
                  label,
                  value: counts[index],
                  to: link({ status, clinic, doctor }),
                }))}
              />
            )}
          </AsyncContent>
        </section>
        <Card title="Clinics" action={<TextLink to="/manage/clinics">Open directory</TextLink>}>
          <AsyncContent {...clinics} onRetry={clinics.reload}>
            {(rows) => (
              <DataTable
                caption="Activity in each clinic"
                rows={rows}
                rowKey={({ id }) => id}
                columns={[
                  {
                    header: 'Clinic',
                    cell: ({ id, name }) => (
                      <TextLink to={link({ clinic: id })}>{name}</TextLink>
                    ),
                  },
                  { header: 'Departments', cell: (row) => row.departments },
                  { header: 'Doctors', cell: (row) => row.doctors },
                  { header: 'Appointments', cell: (row) => row.appointments },
                  { header: 'Waiting', cell: (row) => row.waiting },
                ]}
              />
            )}
          </AsyncContent>
        </Card>
      </div>
    </>
  )
}
