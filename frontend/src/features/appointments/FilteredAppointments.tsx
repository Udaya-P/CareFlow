import AsyncContent from '../../components/common/AsyncContent'
import Card from '../../components/common/Card'
import EmptyState from '../../components/common/EmptyState'
import FilterBar from '../../components/common/FilterBar'
import Pagination from '../../components/common/Pagination'
import Input from '../../components/forms/Input'
import Select from '../../components/forms/Select'
import { useApi } from '../../hooks/useApi'
import { useFilters } from '../../hooks/useFilters'
import { APPOINTMENT_EVENTS, useLiveReload } from '../../hooks/useLiveReload'
import { fetchAppointments } from '../../services/appointmentService'
import AppointmentList from './AppointmentList'
import AppointmentStatusOptions from './AppointmentStatusOptions'

const PAGE_SIZE = 20

interface Props {
  basePath: string
  defaultFrom?: string
  defaultTo?: string
}

/** A filtered, paginated list of appointments, latest first. */
export default function FilteredAppointments({
  basePath,
  defaultFrom = '',
  defaultTo = '',
}: Props) {
  const [filters, setFilters] = useFilters({
    date_from: defaultFrom,
    date_to: defaultTo,
    status: '',
    page: '1',
  })
  const request = { ...filters, page: Number(filters.page), page_size: PAGE_SIZE }
  const appointments = useApi(`filtered:${JSON.stringify(request)}`, (signal) =>
    fetchAppointments(request, signal),
  )
  useLiveReload(appointments.reload, APPOINTMENT_EVENTS)
  return (
    <>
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
      </FilterBar>
      <AsyncContent {...appointments} onRetry={appointments.reload}>
        {({ results, count }) =>
          results.length === 0 ? (
            <EmptyState title="No appointments match">Try other dates or statuses.</EmptyState>
          ) : (
            <Card>
              <AppointmentList appointments={results} basePath={basePath} />
              <Pagination
                page={request.page}
                pageSize={PAGE_SIZE}
                count={count}
                onChange={(page) => setFilters({ page: String(page) })}
              />
            </Card>
          )
        }
      </AsyncContent>
    </>
  )
}
