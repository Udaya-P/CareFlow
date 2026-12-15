import type { CurrentUser, RegistrationInput, User } from '../types/api'
import apiClient, { refreshTokens, revokeRefreshToken } from './apiClient'
import {
  clearSession,
  getAccessToken,
  getRefreshToken,
  startSession,
  type Tokens,
} from './session'

export async function fetchCurrentUser() {
  const { data } = await apiClient.get<CurrentUser>('/auth/me/')
  return data
}

export async function login(username: string, password: string) {
  const { data } = await apiClient.post<Tokens & { user: User }>(
    '/auth/login/',
    { username, password },
    { skipAuth: true },
  )
  startSession(data)
  return fetchCurrentUser()
}

/** Continue the session of a reloaded page. Returns null if there is none. */
export async function restoreSession() {
  if (!getRefreshToken()) return null
  if (!getAccessToken()) await refreshTokens()
  return fetchCurrentUser()
}

export async function register(input: RegistrationInput) {
  await apiClient.post('/auth/register/', input, { skipAuth: true })
}

export function logout() {
  const refresh = getRefreshToken()
  clearSession()
  if (refresh) void revokeRefreshToken(refresh)
}

export async function changePassword(input: {
  old_password: string
  new_password: string
  confirm_password: string
}) {
  await apiClient.post('/auth/change-password/', input)
}
