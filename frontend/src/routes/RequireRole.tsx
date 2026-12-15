import { Navigate, useLocation } from 'react-router'
import Button from '../components/common/Button'
import Spinner from '../components/common/Spinner'
import DashboardLayout from '../components/layout/DashboardLayout'
import MessagePage from '../components/layout/MessagePage'
import { useAuth } from '../context/auth'
import type { Role } from '../types/api'
import { decideAccess } from './access'

/** Guides the visitor. The backend is what actually protects the data. */
export default function RequireRole({ role }: { role: Role }) {
  const { status, user, endedBy, retry } = useAuth()
  const { pathname, search } = useLocation()

  switch (decideAccess(status, user?.role, role)) {
    case 'allow':
      return <DashboardLayout />
    case 'unauthorized':
      return <Navigate to="/unauthorized" replace />
    case 'login': {
      // After logging out on purpose, the next person starts at their own home.
      const from = endedBy === null || endedBy === 'expiry' ? pathname + search : undefined
      return <Navigate to="/login" replace state={{ from }} />
    }
    default:
      return status === 'failed' ? (
        <MessagePage
          title="CareFlow could not be reached"
          action={<Button onClick={retry}>Try again</Button>}
        >
          You are still logged in. Check your connection.
        </MessagePage>
      ) : (
        <Spinner />
      )
  }
}
