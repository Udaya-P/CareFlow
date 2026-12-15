import { NavLink } from 'react-router'
import type { Role } from '../../types/api'
import { homePaths } from '../../routes/access'
import { navigation } from './navigation'

export default function Sidebar({ role, onNavigate }: { role: Role; onNavigate?: () => void }) {
  return (
    <nav aria-label="Main">
      <ul className="space-y-1">
        {navigation[role].map(({ label, to, icon: Icon }) => (
          <li key={to}>
            <NavLink
              to={to}
              end={to === homePaths[role]}
              onClick={onNavigate}
              className={({ isActive }) =>
                `flex min-h-11 items-center gap-3 rounded-lg px-3 font-medium ${
                  isActive ? 'bg-teal-700 text-white' : 'text-slate-700 hover:bg-slate-100'
                }`
              }
            >
              <Icon aria-hidden className="size-5 shrink-0" />
              {label}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  )
}
