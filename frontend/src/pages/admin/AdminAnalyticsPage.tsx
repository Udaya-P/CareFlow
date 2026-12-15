import AsyncContent from '../../components/common/AsyncContent'
import Card from '../../components/common/Card'
import DataTable from '../../components/common/DataTable'
import EmptyState from '../../components/common/EmptyState'
import FilterBar from '../../components/common/FilterBar'
import PageHeader from '../../components/common/PageHeader'
import AnalyticsOverview from '../../features/analytics/AnalyticsOverview'
import { VisitBars } from '../../features/analytics/charts'
import { defaultPeriod } from '../../features/analytics/period'
import PeriodFields from '../../features/analytics/PeriodFields'
import { ClinicSelect, DepartmentSelect, DoctorSelect } from '../../features/FilterFields'
import { useApi } from '../../hooks/useApi'
import { useFilters } from '../../hooks/useFilters'
import { fetchAdminAnalytics } from '../../services/analyticsService'

/** Departments in different clinics share names, so add up equal ones. */
function byDepartmentName(departments: { name: string; total: number }[]) {
  const totals = new Map<string, number>()
  for (const { name, total } of departments) totals.set(name, (totals.get(name) ?? 0) + total)
  return [...totals]
    .map(([name, value]) => ({ name, value }))
    .sort((a, b) => b.value - a.value)
}

export default function AdminAnalyticsPage() {
  const [filters, setFilters] = useFilters({
    ...defaultPeriod(),
    clinic: '',
    department: '',
    doctor: '',
  })
  const { clinic, department, doctor } = filters
  const analytics = useApi(`admin-analytics:${JSON.stringify(filters)}`, (signal) =>
    fetchAdminAnalytics(filters, signal),
  )
  return (
    <>
      <PageHeader title="Analytics" description="Totals for the clinics, without patient data." />
      <FilterBar>
        <PeriodFields
          filters={filters}
          errors={analytics.error?.fields}
          onChange={setFilters}
        />
        <ClinicSelect
          value={clinic}
          onChange={(value) => setFilters({ clinic: value, department: '', doctor: '' })}
        />
        <DepartmentSelect
          clinic={clinic}
          value={department}
          onChange={(value) => setFilters({ department: value, doctor: '' })}
        />
        <DoctorSelect
          clinic={clinic}
          department={department}
          value={doctor}
          onChange={(value) => setFilters({ doctor: value })}
        />
      </FilterBar>
      <AsyncContent {...analytics} onRetry={analytics.reload}>
        {(data) => (
          <div className="space-y-6">
            <AnalyticsOverview data={data} />
            <div className="grid gap-6 lg:grid-cols-2">
              <VisitBars
                title="Visits by clinic"
                nameLabel="Clinic"
                data={data.clinics.map(({ name, total }) => ({ name, value: total }))}
              />
              <VisitBars
                title="Visits by department"
                description={
                  clinic ? undefined : 'Departments with the same name are added together.'
                }
                nameLabel="Department"
                data={byDepartmentName(data.departments)}
              />
            </div>
            <Card title="Doctor workload">
              {data.doctors.length === 0 ? (
                <EmptyState title="No visits in this period" />
              ) : (
                <DataTable
                  caption="Visits for each doctor"
                  rows={data.doctors}
                  rowKey={({ id }) => id}
                  columns={[
                    { header: 'Doctor', cell: ({ name }) => `Dr. ${name}` },
                    { header: 'Department', cell: (row) => row.department },
                    { header: 'Clinic', cell: (row) => row.clinic },
                    { header: 'All visits', cell: (row) => row.total },
                    { header: 'Completed', cell: (row) => row.completed },
                    { header: 'Cancelled', cell: (row) => row.cancelled },
                    { header: 'No-shows', cell: (row) => row.no_show },
                  ]}
                />
              )}
            </Card>
          </div>
        )}
      </AsyncContent>
    </>
  )
}
