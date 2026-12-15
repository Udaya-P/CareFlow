import AsyncContent from '../../components/common/AsyncContent'
import Button from '../../components/common/Button'
import Card from '../../components/common/Card'
import EmptyState from '../../components/common/EmptyState'
import FilterBar from '../../components/common/FilterBar'
import PageHeader from '../../components/common/PageHeader'
import Pagination from '../../components/common/Pagination'
import Input from '../../components/forms/Input'
import { useCurrentUser } from '../../context/auth'
import { useApi } from '../../hooks/useApi'
import { useFilters } from '../../hooks/useFilters'
import { COMPLETED_VISIT_EVENTS, useLiveReload } from '../../hooks/useLiveReload'
import { homePaths } from '../../routes/access'
import { fetchRecords } from '../../services/recordService'
import RecordList from './RecordList'

const PAGE_SIZE = 20

/** Medical records for patients (their own) and doctors (their own visits). */
export default function RecordsPage() {
  const { role } = useCurrentUser()
  const isDoctor = role === 'DOCTOR'
  const [filters, setFilters] = useFilters({
    date_from: '',
    date_to: '',
    patient: '',
    page: '1',
  })
  const request = { ...filters, page: Number(filters.page), page_size: PAGE_SIZE }
  const records = useApi(`records:${JSON.stringify(request)}`, (signal) =>
    fetchRecords(request, signal),
  )
  useLiveReload(records.reload, COMPLETED_VISIT_EVENTS, { canPoll: false })

  return (
    <>
      <PageHeader
        title="Medical records"
        description={
          isDoctor
            ? 'Records from your own consultations.'
            : 'Each record appears once your doctor completes the visit.'
        }
      />
      <FilterBar>
        <Input
          label="Visits from"
          type="date"
          value={filters.date_from}
          onChange={(event) => setFilters({ date_from: event.target.value })}
        />
        <Input
          label="Visits to"
          type="date"
          value={filters.date_to}
          onChange={(event) => setFilters({ date_to: event.target.value })}
        />
        {filters.patient && (
          <Button
            variant="secondary"
            className="self-end"
            onClick={() => setFilters({ patient: '' })}
          >
            Show all patients
          </Button>
        )}
      </FilterBar>
      <AsyncContent data={records.data} error={records.error} onRetry={records.reload}>
        {({ results, count }) =>
          results.length === 0 ? (
            <EmptyState title="No medical records">
              {filters.date_from || filters.date_to
                ? 'No visits match these dates.'
                : 'Records from completed visits will appear here.'}
            </EmptyState>
          ) : (
            <Card>
              <RecordList records={results} basePath={`${homePaths[role]}/records`} />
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
