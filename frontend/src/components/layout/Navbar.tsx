import { LogOut, Menu } from 'lucide-react'
import { Link } from 'react-router'
import { useAuth, useCurrentUser } from '../../context/auth'
import NotificationBell from '../../features/notifications/NotificationBell'
import { confirmDiscard } from '../../hooks/useUnsavedChanges'
import { homePaths } from '../../routes/access'
import Button from '../common/Button'
import Brand from './Brand'
import LiveIndicator from './LiveIndicator'
import { roleLabels } from './navigation'

interface Props {
  isMenuOpen: boolean
  onOpenMenu: () => void
}

export default function Navbar({ isMenuOpen, onOpenMenu }: Props) {
  const { logout } = useAuth()
  const user = useCurrentUser()
  const home = homePaths[user.role]

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-slate-200 bg-white px-4 sm:px-6">
      <button
        type="button"
        onClick={onOpenMenu}
        aria-label="Open menu"
        aria-expanded={isMenuOpen}
        className="-ml-2 rounded-lg p-2 text-slate-700 hover:bg-slate-100 lg:hidden"
      >
        <Menu aria-hidden className="size-6" />
      </button>
      <Brand to={home} />
      <LiveIndicator />
      <Link
        to={`${home}/account`}
        className="ml-auto min-w-0 rounded-lg px-2 py-1 text-right hover:bg-slate-100"
      >
        <span className="block truncate text-sm font-medium text-slate-900">
          {`${user.first_name} ${user.last_name}`.trim() || user.username}
        </span>
        <span className="block truncate text-xs text-slate-600">{roleLabels[user.role]}</span>
      </Link>
      <NotificationBell />
      <Button
        variant="secondary"
        size="small"
        onClick={() => {
          if (confirmDiscard()) logout()
        }}
      >
        <LogOut aria-hidden className="size-4" />
        <span className="sr-only sm:not-sr-only">Log out</span>
      </Button>
    </header>
  )
}
