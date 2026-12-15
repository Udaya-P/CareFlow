import { useEffect, useState } from 'react'
import { Outlet, useLocation } from 'react-router'
import { useAuth, useCurrentUser } from '../../context/auth'
import { startRealtime, stopRealtime } from '../../services/realtime'
import Dialog from '../common/Dialog'
import Navbar from './Navbar'
import Sidebar from './Sidebar'

export default function DashboardLayout() {
  const { id, role } = useCurrentUser()
  const { reloadUser } = useAuth()
  const { pathname } = useLocation()
  const [isMenuOpen, setIsMenuOpen] = useState(false)

  // Logging out unmounts this layout, which closes the connection.
  useEffect(() => {
    startRealtime(reloadUser)
    return stopRealtime
  }, [id, reloadUser])

  useEffect(() => {
    // Braces matter: newer browsers return a Promise here, which React would
    // mistake for a clean-up function.
    window.scrollTo(0, 0)
  }, [pathname])

  return (
    <>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-lg focus:bg-white focus:p-3"
      >
        Skip to content
      </a>
      <Navbar isMenuOpen={isMenuOpen} onOpenMenu={() => setIsMenuOpen(true)} />
      {isMenuOpen && (
        <Dialog title="Menu" placement="left" onClose={() => setIsMenuOpen(false)}>
          <Sidebar role={role} onNavigate={() => setIsMenuOpen(false)} />
        </Dialog>
      )}
      <div className="lg:grid lg:grid-cols-[15rem_1fr]">
        <aside className="sticky top-16 hidden h-[calc(100dvh-4rem)] border-r border-slate-200 bg-white p-4 lg:block">
          <Sidebar role={role} />
        </aside>
        <main id="main" className="mx-auto w-full max-w-6xl min-w-0 px-4 py-8 sm:px-6">
          <Outlet />
        </main>
      </div>
    </>
  )
}
