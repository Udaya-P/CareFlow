import { createContext, useContext } from 'react'
import type { AuthStatus } from '../routes/access'
import type { CurrentUser, RegistrationInput } from '../types/api'

export interface AuthContextValue {
  status: AuthStatus
  user: CurrentUser | null
  /** Why the visitor is anonymous, if they were logged in before. */
  endedBy: 'logout' | 'expiry' | 'password-change' | null
  login: (username: string, password: string) => Promise<void>
  register: (input: RegistrationInput) => Promise<void>
  logout: (reason?: 'logout' | 'password-change') => void
  /** Load the session again after a failure to reach the server. */
  retry: () => void
  /** Load the user again after their role or clinic changed. */
  reloadUser: () => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth() {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside AuthProvider.')
  return value
}

/** The logged-in user, for pages that only exist behind a role check. */
export function useCurrentUser() {
  const { user } = useAuth()
  if (!user) throw new Error('This page needs a logged-in user.')
  return user
}
