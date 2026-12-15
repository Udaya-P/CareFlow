import { Outlet } from 'react-router'
import { useAuth } from '../../context/auth'
import { homePaths } from '../../routes/access'
import LinkButton from '../common/LinkButton'
import Brand from './Brand'

export default function PublicLayout() {
  const { user } = useAuth()
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
          <Brand />
          <nav aria-label="Account" className="flex gap-2">
            {user ? (
              <LinkButton to={homePaths[user.role]} size="small">
                Open dashboard
              </LinkButton>
            ) : (
              <>
                <LinkButton to="/login" variant="ghost" size="small">
                  Log in
                </LinkButton>
                <LinkButton to="/register" size="small">
                  Register
                </LinkButton>
              </>
            )}
          </nav>
        </div>
      </header>
      <main className="flex grow flex-col">
        <Outlet />
      </main>
      <footer className="border-t border-slate-200 bg-white px-4 py-6 text-center text-sm text-slate-600">
        CareFlow is a learning project that uses fictional data. Do not use it for real medical
        care.
      </footer>
    </div>
  )
}
