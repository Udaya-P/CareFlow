import AsyncContent from '../../components/common/AsyncContent'
import Card from '../../components/common/Card'
import EmptyState from '../../components/common/EmptyState'
import FilterBar from '../../components/common/FilterBar'
import PageHeader from '../../components/common/PageHeader'
import Pagination from '../../components/common/Pagination'
import Select from '../../components/forms/Select'
import { useApi } from '../../hooks/useApi'
import { useFilters } from '../../hooks/useFilters'
import { NOTIFICATION_EVENTS, useLiveReload } from '../../hooks/useLiveReload'
import { fetchNotifications } from '../../services/notificationService'
import MarkAllReadButton from './MarkAllReadButton'
import NotificationList from './NotificationList'

const PAGE_SIZE = 20

/** Every notification of the logged-in user, for all four roles. */
export default function NotificationsPage() {
  const [filters, setFilters] = useFilters({ is_read: '', page: '1' })
  const request = { ...filters, page: Number(filters.page), page_size: PAGE_SIZE }
  const notifications = useApi(`notifications:${JSON.stringify(request)}`, (signal) =>
    fetchNotifications(request, signal),
  )
  useLiveReload(notifications.reload, NOTIFICATION_EVENTS)

  return (
    <>
      <PageHeader title="Notifications" actions={<MarkAllReadButton />} />
      <FilterBar>
        <Select
          label="Show"
          value={filters.is_read}
          onChange={(event) => setFilters({ is_read: event.target.value })}
        >
          <option value="">All</option>
          <option value="false">Unread</option>
          <option value="true">Read</option>
        </Select>
      </FilterBar>
      <AsyncContent {...notifications} onRetry={notifications.reload}>
        {({ results, count }) =>
          results.length === 0 ? (
            <EmptyState title="No notifications here">
              News about your own appointments appears here.
            </EmptyState>
          ) : (
            <Card>
              <NotificationList notifications={results} />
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
