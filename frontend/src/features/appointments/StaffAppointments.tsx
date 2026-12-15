import AsyncContent from '../../components/common/AsyncContent'
import DataTable, { type Column } from '../../components/common/DataTable'
import EmptyState from '../../components/common/EmptyState'
import FilterBar from '../../components/common/FilterBar'
import PageHeader from '../../components/common/PageHeader'
import Pagination from '../../components/common/Pagination'
import StatusBadge from '../../components/common/StatusBadge'
import Input from '../../components/forms/Input'
import Select from '../../components/forms/Select'
import { useCurrentUser } from '../../context/auth'
import { useApi } from '../../hooks/useApi'
import { useFilters } from '../../hooks/useFilters'
import { APPOINTMENT_EVENTS, useLiveReload } from '../../hooks/useLiveReload'
import { fetchAppointments } from '../../services/appointmentService'
import type { Appointment } from '../../types/api'
import { dateOf, formatDate, formatTime, today } from '../../utils/dates'
import { doctorName } from '../../utils/format'
import { ClinicSelect, DoctorSelect } from '../FilterFields'
import AppointmentActions from './AppointmentActions'
import AppointmentStatusOptions from './AppointmentStatusOptions'

const PAGE_SIZE = 20

/** The appointment desk, for receptionists (their clinic) and admins (every clinic). */
export default function StaffAppointments() {
  const { role, profile } = useCurrentUser()
  const isAdmin = role === 'ADMIN'
  const [filters, setFilters] = useFilters({
    date_from: today(),
    date_to: today(),
    status: '',
    clinic: '',
    doctor: '',
    page: '1',
  })
  const request = { ...filters, page: Number(filters.page), page_size: PAGE_SIZE }
  const appointments = useApi(`appointments:${JSON.stringify(request)}`, (signal) =>
    fetchAppointments(request, signal),
  )
  useLiveReload(appointments.reload, APPOINTMENT_EVENTS)

  const columns: Column<Appointment>[] = [
    {
      header: 'Time',
      cell: ({ start_time }) => (
        <>
          <p className="font-medium whitespace-nowrap text-slate-900">
            {formatTime(start_time)}
          </p>
          <p className="text-sm whitespace-nowrap text-slate-600">
            {formatDate(dateOf(start_time))}
          </p>
        </>
      ),
    },
    {
      header: 'Patient',
      cell: ({ patient }) => (
        <>
          <p className="font-medium text-slate-900">{patient?.name}</p>
          <p className="text-sm text-slate-600">{patient?.phone_number}</p>
        </>
      ),
    },
    {
      header: 'Doctor',
      cell: ({ doctor, department, clinic }) => (
        <>
          <p>{doctorName(doctor)}</p>
          <p className="text-sm text-slate-600">
            {department.name}
            {isAdmin && `, ${clinic.name}`}
          </p>
        </>
      ),
    },
    { header: 'Status', cell: ({ status }) => <StatusBadge status={status} /> },
    {
      header: 'Actions',
      cell: (appointment) => (
        <AppointmentActions
          appointment={appointment}
          onChanged={() => void appointments.reload()}
        />
      ),
    },
  ]

  return (
    <>
      <PageHeader
        title="Appointments"
        description={
          isAdmin ? 'Every clinic. Latest times first.' : `${profile?.clinic?.name}. Latest times first.`
        }
      />
      <FilterBar>
        <Input
          label="From"
          type="date"
          value={filters.date_from}
          onChange={(event) => setFilters({ date_from: event.target.value })}
        />
        <Input
          label="To"
          type="date"
          value={filters.date_to}
          onChange={(event) => setFilters({ date_to: event.target.value })}
        />
        <Select
          label="Status"
          value={filters.status}
          onChange={(event) => setFilters({ status: event.target.value })}
        >
          <AppointmentStatusOptions />
        </Select>
        {isAdmin && (
          <ClinicSelect
            value={filters.clinic}
            onChange={(clinic) => setFilters({ clinic, doctor: '' })}
          />
        )}
        <DoctorSelect
          clinic={isAdmin ? filters.clinic : (profile?.clinic?.id ?? '')}
          value={filters.doctor}
          onChange={(doctor) => setFilters({ doctor })}
        />
      </FilterBar>
      <AsyncContent
        data={appointments.data}
        error={appointments.error}
        onRetry={appointments.reload}
      >
        {({ results, count }) =>
          results.length === 0 ? (
            <EmptyState title="No appointments match these filters">
              Change the dates or clear the status.
            </EmptyState>
          ) : (
            <div className="rounded-xl border border-slate-200 bg-white p-3 sm:p-4">
              <DataTable
                caption="Appointments"
                columns={columns}
                rows={results}
                rowKey={({ id }) => id}
              />
              <Pagination
                page={request.page}
                pageSize={PAGE_SIZE}
                count={count}
                onChange={(page) => setFilters({ page: String(page) })}
              />
            </div>
          )
        }
      </AsyncContent>
    </>
  )
}
