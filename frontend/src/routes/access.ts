import type { Role } from '../types/api'

export type AuthStatus = 'loading' | 'failed' | 'anonymous' | 'authenticated'

export const homePaths: Record<Role, string> = {
  PATIENT: '/patient',
  DOCTOR: '/doctor',
  RECEPTIONIST: '/receptionist',
  ADMIN: '/manage',
}

/** What a role's pages should do for the current visitor. */
export function decideAccess(status: AuthStatus, role: Role | undefined, allowed: Role) {
  if (status === 'loading' || status === 'failed') return 'wait'
  if (status === 'anonymous' || !role) return 'login'
  return role === allowed ? 'allow' : 'unauthorized'
}

/** Where to go after logging in. Never another role's page or another site. */
export function pathAfterLogin(role: Role, requested?: string | null) {
  const home = homePaths[role]
  return requested === home || requested?.startsWith(`${home}/`) ? requested : home
}
