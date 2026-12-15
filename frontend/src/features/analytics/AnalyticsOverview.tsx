import StatGrid, { type Stat } from '../../components/common/StatGrid'
import type { Analytics, AppointmentStatus } from '../../types/api'
import { VisitBars, VisitTrend } from './charts'

const statusLabels: Record<AppointmentStatus, string> = {
  BOOKED: 'Booked',
  CONFIRMED: 'Confirmed',
  CHECKED_IN: 'Checked in',
  IN_PROGRESS: 'In consultation',
  COMPLETED: 'Completed',
  CANCELLED: 'Cancelled',
  NO_SHOW: 'No-show',
}

/** The API sends null when there is nothing to calculate with. That is not 0. */
function measure(value: number | null, unit: string) {
  return value === null ? (
    <span className="text-lg font-normal text-slate-500">Not available</span>
  ) : (
    `${value}${unit}`
  )
}

function Section({ title, note, stats }: { title: string; note?: string; stats: Stat[] }) {
  return (
    <section aria-label={title}>
      <h2 className="mb-3 text-lg font-semibold">{title}</h2>
      <StatGrid stats={stats} />
      {note && <p className="mt-2 text-sm text-slate-600">{note}</p>}
    </section>
  )
}

/** The numbers and charts that doctors and admins have in common. */
export default function AnalyticsOverview({ data }: { data: Analytics }) {
  const { summary, documentation } = data
  return (
    <>
      <Section
        title="Visits"
        note={`${summary.rescheduled} of the cancelled visits were rescheduled. ${summary.unresolved} past visits were never checked in, cancelled or marked as a no-show.`}
        stats={[
          { label: 'All visits', value: summary.total },
          { label: 'Completed', value: summary.completed },
          { label: 'Upcoming in this period', value: summary.upcoming },
          { label: 'Cancelled', value: summary.cancelled },
          { label: 'No-shows', value: summary.no_show },
          { label: 'Cancellation rate', value: measure(summary.cancellation_rate, '%') },
        ]}
      />
      <Section
        title="Time and capacity"
        note={`Based on ${summary.waiting_visits} waits, ${summary.consultation_visits} finished consultations, and ${summary.occupied_slots} used of ${summary.offered_slots} slots that have started.`}
        stats={[
          {
            label: 'Average wait after check-in',
            value: measure(summary.average_waiting_minutes, ' min'),
          },
          {
            label: 'Average consultation',
            value: measure(summary.average_consultation_minutes, ' min'),
          },
          { label: 'Slots used', value: measure(summary.slot_utilization, '%') },
          { label: 'No-show rate', value: measure(summary.no_show_rate, '%') },
        ]}
      />
      <VisitTrend
        title="Visits per day"
        description="By the date of the visit, not the date it was booked."
        data={data.daily}
      />
      <VisitBars
        title="Visits by status"
        nameLabel="Status"
        data={data.statuses.map(({ status, count }) => ({
          name: statusLabels[status],
          value: count,
        }))}
      />
      <Section
        title="Documentation agent"
        note="By the date of the request. Generated includes drafts reviewed later."
        stats={[
          { label: 'Requested', value: documentation.requested },
          { label: 'Generated', value: documentation.generated },
          { label: 'Approved', value: documentation.approved },
          { label: 'Rejected', value: documentation.rejected },
          { label: 'Failed', value: documentation.failed },
        ]}
      />
    </>
  )
}
