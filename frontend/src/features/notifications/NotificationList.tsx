import { Link } from 'react-router'
import Button from '../../components/common/Button'
import { useCurrentUser } from '../../context/auth'
import { useToast } from '../../context/toast'
import { useMutation } from '../../hooks/useMutation'
import { homePaths } from '../../routes/access'
import { markRead } from '../../services/notificationService'
import type { Notification, Role } from '../../types/api'
import { formatDateTime } from '../../utils/dates'

/** Only patients and doctors have a page for a single appointment. */
function linkFor(role: Role, { appointment_id, notification_type }: Notification) {
  if (!appointment_id || (role !== 'PATIENT' && role !== 'DOCTOR')) return null
  if (notification_type === 'QUEUE_UPDATE') return `${homePaths[role]}/queue`
  return `${homePaths[role]}/appointments/${appointment_id}`
}

interface Props {
  notifications: Notification[]
  onNavigate?: () => void
}

export default function NotificationList({ notifications, onNavigate }: Props) {
  const { role } = useCurrentUser()
  const { run, isPending } = useMutation()
  const showToast = useToast()

  const read = async (id: string) => {
    const result = await run(() => markRead(id))
    if (result && !result.ok) showToast(result.error.message, 'error')
  }

  return (
    <ul className="divide-y divide-slate-200">
      {notifications.map((notification) => {
        const { id, title, message, created_at, is_read } = notification
        const link = linkFor(role, notification)
        return (
          <li key={id} className="flex items-start gap-3 py-3">
            <span
              aria-hidden
              className={`mt-2 size-2 shrink-0 rounded-full ${is_read ? '' : 'bg-teal-700'}`}
            />
            <div className="min-w-0 grow">
              <p className={is_read ? 'text-slate-700' : 'font-medium text-slate-900'}>
                {!is_read && <span className="sr-only">Unread: </span>}
                {link ? (
                  <Link
                    to={link}
                    className="hover:underline"
                    onClick={() => {
                      if (!is_read) void read(id)
                      onNavigate?.()
                    }}
                  >
                    {title}
                  </Link>
                ) : (
                  title
                )}
              </p>
              <p className="text-sm break-words text-slate-600">{message}</p>
              <p className="mt-1 text-xs text-slate-500">{formatDateTime(created_at)}</p>
            </div>
            {!is_read && (
              <Button
                variant="ghost"
                size="small"
                disabled={isPending}
                aria-label={`Mark as read: ${title}`}
                onClick={() => read(id)}
              >
                Mark read
              </Button>
            )}
          </li>
        )
      })}
    </ul>
  )
}
