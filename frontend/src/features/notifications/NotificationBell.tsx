import { Bell } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import AsyncContent from '../../components/common/AsyncContent'
import { useCurrentUser } from '../../context/auth'
import { useToast } from '../../context/toast'
import { useApi } from '../../hooks/useApi'
import { NOTIFICATION_EVENTS, useLiveReload } from '../../hooks/useLiveReload'
import { homePaths } from '../../routes/access'
import { countUnread, fetchNotifications } from '../../services/notificationService'
import { subscribeToEvents } from '../../services/realtime'
import MarkAllReadButton from './MarkAllReadButton'
import NotificationList from './NotificationList'

const PANEL_ID = 'notification-panel'

/** The bell, its unread count and a panel with the latest notifications. */
export default function NotificationBell() {
  const { role } = useCurrentUser()
  const showToast = useToast()
  const unread = useApi('unread-count', countUnread)
  useLiveReload(unread.reload, NOTIFICATION_EVENTS)
  const panel = useRef<HTMLDivElement>(null)
  const [isOpen, setIsOpen] = useState(false)
  const count = unread.data ?? 0

  // The one event that a patient should not miss while on another page.
  useEffect(() => {
    if (role !== 'PATIENT') return
    return subscribeToEvents((type) => {
      if (type === 'queue.called') showToast('The doctor is ready for you. Please go in.')
    })
  }, [role, showToast])

  return (
    <>
      <button
        type="button"
        popoverTarget={PANEL_ID}
        aria-label={count ? `Notifications, ${count} unread` : 'Notifications'}
        className="relative shrink-0 rounded-lg p-2 text-slate-700 hover:bg-slate-100"
      >
        <Bell aria-hidden className="size-6" />
        {count > 0 && (
          <span
            aria-hidden
            className="absolute top-0 right-0 min-w-5 rounded-full bg-red-700 px-1 text-center text-xs leading-5 font-medium text-white"
          >
            {count > 99 ? '99+' : count}
          </span>
        )}
      </button>
      {/* The browser closes a popover on Escape or a click outside. */}
      <div
        ref={panel}
        id={PANEL_ID}
        popover="auto"
        role="region"
        aria-label="Notifications"
        onToggle={(event) => setIsOpen(event.newState === 'open')}
        className="fixed inset-auto top-16 right-2 m-0 max-h-[calc(100dvh-5rem)] w-96 max-w-[calc(100vw-1rem)] overflow-y-auto rounded-xl border border-slate-200 bg-white p-4 shadow-xl"
      >
        {isOpen && (
          <LatestNotifications
            hasUnread={count > 0}
            historyPath={`${homePaths[role]}/notifications`}
            onNavigate={() => panel.current?.hidePopover()}
          />
        )}
      </div>
    </>
  )
}

interface LatestProps {
  hasUnread: boolean
  historyPath: string
  onNavigate: () => void
}

function LatestNotifications({ hasUnread, historyPath, onNavigate }: LatestProps) {
  const latest = useApi('latest-notifications', (signal) =>
    fetchNotifications({ page_size: 6 }, signal),
  )
  useLiveReload(latest.reload, NOTIFICATION_EVENTS)
  return (
    <>
      <div className="flex min-h-9 items-center justify-between gap-4">
        <h2 className="text-lg font-semibold">Notifications</h2>
        {hasUnread && <MarkAllReadButton />}
      </div>
      <AsyncContent {...latest} onRetry={latest.reload} skeletonRows={3}>
        {({ results }) =>
          results.length === 0 ? (
            <p className="py-6 text-center text-slate-600">You have no notifications.</p>
          ) : (
            <NotificationList notifications={results} onNavigate={onNavigate} />
          )
        }
      </AsyncContent>
      <Link
        to={historyPath}
        onClick={onNavigate}
        className="mt-2 block rounded-lg py-2 text-center font-medium text-teal-800 hover:bg-teal-50"
      >
        See all notifications
      </Link>
    </>
  )
}
