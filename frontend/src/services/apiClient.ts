import axios, { isAxiosError, type InternalAxiosRequestConfig } from 'axios'
import {
  expireSession,
  getAccessToken,
  getRefreshToken,
  getSessionNumber,
  saveTokens,
  type Tokens,
} from './session.ts'

declare module 'axios' {
  interface AxiosRequestConfig {
    /** Send no access token, and never refresh. Used by login, refresh and logout. */
    skipAuth?: boolean
    /** Set on the single retry that follows a refresh. */
    isRetry?: boolean
    /** The login this request belongs to. Set automatically. */
    session?: number
  }
}

const apiClient = axios.create({
  // Optional chaining because import.meta.env does not exist when Node runs the tests.
  baseURL: import.meta.env?.VITE_API_BASE_URL,
  timeout: 15_000,
})

apiClient.interceptors.request.use((config) => {
  config.session ??= getSessionNumber()
  const token = getAccessToken()
  if (token && !config.skipAuth) config.headers.Authorization = `Bearer ${token}`
  return config
})

apiClient.interceptors.response.use(undefined, async (error: unknown) => {
  if (!isAxiosError(error) || error.response?.status !== 401) throw error
  const request = error.config
  if (!request || request.skipAuth || request.isRetry) throw error
  // Never repeat a request after a logout, perhaps as a different user.
  if (request.session !== getSessionNumber()) throw error

  // Another request may have refreshed the token while this one was running.
  if (!getAccessToken() || usedToken(request) === getAccessToken()) await refreshTokens()

  // Safe for every method: a 401 means the server did not run the request.
  return apiClient.request({ ...request, isRetry: true })
})

function usedToken(request: InternalAxiosRequestConfig) {
  return String(request.headers.Authorization ?? '').replace('Bearer ', '')
}

let pendingRefresh: { session: number; promise: Promise<void> } | null = null

/**
 * Get new tokens. The backend accepts each refresh token once, so requests that
 * fail together must share one refresh.
 */
export function refreshTokens(): Promise<void> {
  const session = getSessionNumber()
  if (pendingRefresh?.session === session) return pendingRefresh.promise

  const promise = requestNewTokens(session).finally(() => {
    if (pendingRefresh?.promise === promise) pendingRefresh = null
  })
  pendingRefresh = { session, promise }
  return promise
}

async function requestNewTokens(session: number) {
  const refresh = getRefreshToken()
  if (!refresh) {
    expireSession()
    throw new Error('There is no session to refresh.')
  }
  let tokens: Tokens
  try {
    const { data } = await apiClient.post<Tokens>(
      '/auth/token/refresh/',
      { refresh },
      { skipAuth: true },
    )
    tokens = data
  } catch (error) {
    // Only a refusal ends the session. A network failure can be tried again.
    const isRefused =
      isAxiosError(error) && [400, 401].includes(error.response?.status ?? 0)
    if (isRefused && getSessionNumber() === session) expireSession()
    throw error
  }
  if (getSessionNumber() !== session) {
    // The user logged out while waiting, so these tokens must not stay usable.
    await revokeRefreshToken(tokens.refresh)
    throw new Error('The session ended during the refresh.')
  }
  saveTokens(tokens)
}

/** Best effort: the user is logged out in this tab even if the request fails. */
export async function revokeRefreshToken(refresh: string) {
  await apiClient.post('/auth/logout/', { refresh }, { skipAuth: true }).catch(() => {})
}

export default apiClient
