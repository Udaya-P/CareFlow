// Holds the tokens. The access token stays in memory. The refresh token is kept
// in sessionStorage so that reloading the page does not log the user out.
// Closing the tab removes it. A script injected into the page could read it.

const REFRESH_TOKEN_KEY = 'careflow.refresh-token'

let accessToken: string | null = null
// Changes on every login and logout, so late responses can be recognised.
let sessionNumber = 0
let onExpired: () => void = () => {}

export interface Tokens {
  access: string
  refresh: string
}

export const getAccessToken = () => accessToken
export const getRefreshToken = () => sessionStorage.getItem(REFRESH_TOKEN_KEY)
export const getSessionNumber = () => sessionNumber

export function saveTokens(tokens: Tokens) {
  accessToken = tokens.access
  sessionStorage.setItem(REFRESH_TOKEN_KEY, tokens.refresh)
}

export function startSession(tokens: Tokens) {
  sessionNumber += 1
  saveTokens(tokens)
}

export function clearSession() {
  sessionNumber += 1
  accessToken = null
  sessionStorage.removeItem(REFRESH_TOKEN_KEY)
}

export function expireSession() {
  clearSession()
  onExpired()
}

/** Register what happens when the session can no longer be refreshed. */
export function setSessionExpiredHandler(handler: () => void) {
  onExpired = handler
}
