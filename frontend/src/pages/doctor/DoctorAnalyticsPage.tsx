import AsyncContent from '../../components/common/AsyncContent'
import FilterBar from '../../components/common/FilterBar'
import PageHeader from '../../components/common/PageHeader'
import AnalyticsOverview from '../../features/analytics/AnalyticsOverview'
import { defaultPeriod } from '../../features/analytics/period'
import PeriodFields from '../../features/analytics/PeriodFields'
import { useApi } from '../../hooks/useApi'
import { useFilters } from '../../hooks/useFilters'
import { fetchDoctorAnalytics } from '../../services/analyticsService'

export default function DoctorAnalyticsPage() {
  const [filters, setFilters] = useFilters(defaultPeriod())
  const analytics = useApi(`doctor-analytics:${JSON.stringify(filters)}`, (signal) =>
    fetchDoctorAnalytics(filters, signal),
  )
  return (
    <>
      <PageHeader title="Analytics" description="Your own visits only." />
      <FilterBar>
        <PeriodFields
          filters={filters}
          errors={analytics.error?.fields}
          onChange={setFilters}
        />
      </FilterBar>
      <AsyncContent {...analytics} onRetry={analytics.reload}>
        {(data) => (
          <div className="space-y-6">
            <AnalyticsOverview data={data} />
          </div>
        )}
      </AsyncContent>
    </>
  )
}
