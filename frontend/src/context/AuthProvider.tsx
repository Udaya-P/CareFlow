import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import * as authService from '../services/authService'
import { getRefreshToken, setSessionExpiredHandler } from '../services/session'
import type { CurrentUser, RegistrationInput } from '../types/api'
import type { AuthStatus } from '../routes/access'
import { AuthContext, type AuthContextValue } from './auth'

interface AuthState {
  status: AuthStatus
  user: CurrentUser | null
  endedBy: AuthContextValue['endedBy']
}

const anonymous = (endedBy: AuthState['endedBy']): AuthState => ({
  status: 'anonymous',
  user: null,
  endedBy,
})
const authenticated = (user: CurrentUser): AuthState => ({
  status: 'authenticated',
  user,
  endedBy: null,
})

export default function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>(() =>
    getRefreshToken() ? { status: 'loading', user: null, endedBy: null } : anonymous(null),
  )

  const restore = useCallback(() => {
    authService
      .restoreSession()
      .then((user) => setState(user ? authenticated(user) : anonymous(null)))
      .catch(() => {
        // If the token was refused, the expiry handler has already logged out.
        if (getRefreshToken()) setState({ status: 'failed', user: null, endedBy: null })
      })
  }, [])

  useEffect(() => {
    setSessionExpiredHandler(() => setState(anonymous('expiry')))
    if (getRefreshToken()) restore()
  }, [restore])

  const login = useCallback(async (username: string, password: string) => {
    setState(authenticated(await authService.login(username, password)))
  }, [])

  const register = useCallback(
    async (input: RegistrationInput) => {
      await authService.register(input)
      await login(input.username, input.password)
    },
    [login],
  )

  const logout = useCallback((reason: 'logout' | 'password-change' = 'logout') => {
    authService.logout()
    // Every page unmounts, which also discards the data it loaded.
    setState(anonymous(reason))
  }, [])

  const retry = useCallback(() => {
    setState({ status: 'loading', user: null, endedBy: null })
    restore()
  }, [restore])

  const value = useMemo(
    () => ({ ...state, login, register, logout, retry, reloadUser: restore }),
    [state, login, register, logout, retry, restore],
  )
  return <AuthContext value={value}>{children}</AuthContext>
}
