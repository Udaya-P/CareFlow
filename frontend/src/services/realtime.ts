// One WebSocket for each tab. Events carry no data worth showing: they only say
// that something changed, and pages then load it again through the REST API.

import { refreshTokens } from './apiClient'
import { getAccessToken, getSessionNumber } from './session'

export type LiveStatus = 'live' | 'reconnecting' | 'offline'

/**
 * An event type from the backend, or "resync" after every connection, because
 * events may have been missed while there was none.
 */
type Listener = (type: string) => void

const CONNECT_TIMEOUT_MS = 10_000
const PING_EVERY_MS = 25_000
const PONG_TIMEOUT_MS = 10_000
const MAX_DELAY_MS = 30_000
const FAILURES_BEFORE_OFFLINE = 4
// Close codes from apps/realtime/consumers.py.
const NOT_AUTHENTICATED = 4401
const ACCESS_CHANGED = 4403

const listeners = new Set<Listener>()
const statusListeners = new Set<() => void>()

let status: LiveStatus = 'reconnecting'
let socket: WebSocket | null = null
let isStarted = false
let failures = 0
let reconnectTimer: number | undefined
// Waits for "ready", then alternates between sending a ping and expecting a reply.
let watchdog: number | undefined
let onAccessChanged: () => void = () => {}

export function subscribeToEvents(listener: Listener) {
  listeners.add(listener)
  return () => void listeners.delete(listener)
}

export function subscribeToStatus(listener: () => void) {
  statusListeners.add(listener)
  return () => void statusListeners.delete(listener)
}

export const getLiveStatus = () => status

/** Tell this tab about its own change, which also works without a connection. */
export const emitLocally: Listener = (type) => listeners.forEach((listener) => listener(type))

/** Connect. `accessChanged` runs when the user's role or clinic has changed. */
export function startRealtime(accessChanged: () => void) {
  stopRealtime()
  isStarted = true
  failures = 0
  onAccessChanged = accessChanged
  setStatus('reconnecting')
  window.addEventListener('online', connectNow)
  window.addEventListener('offline', handleOffline)
  // A timer, so that mounting twice in development opens one connection.
  reconnectTimer = window.setTimeout(connect)
}

export function stopRealtime() {
  isStarted = false
  window.removeEventListener('online', connectNow)
  window.removeEventListener('offline', handleOffline)
  window.clearTimeout(reconnectTimer)
  dropSocket()
}

function setStatus(next: LiveStatus) {
  if (status === next) return
  status = next
  statusListeners.forEach((listener) => listener())
}

function dropSocket() {
  window.clearTimeout(watchdog)
  const old = socket
  socket = null
  // Its late messages are ignored, because it is no longer the current socket.
  old?.close()
}

function connectNow() {
  failures = 0
  window.clearTimeout(reconnectTimer)
  void connect()
}

function handleOffline() {
  dropSocket()
  window.clearTimeout(reconnectTimer)
  setStatus('offline')
}

async function connect() {
  const session = getSessionNumber()
  if (!getAccessToken()) {
    try {
      await refreshTokens()
    } catch {
      // A refused token has already logged the user out, which stops everything.
      if (isStarted && session === getSessionNumber()) retryLater()
      return
    }
  }
  if (!isStarted || session !== getSessionNumber()) return

  dropSocket()
  const current = new WebSocket(eventsUrl())
  socket = current
  watchdog = window.setTimeout(handleSilence, CONNECT_TIMEOUT_MS)

  // The token is the first message and never part of the URL.
  current.onopen = () =>
    current.send(JSON.stringify({ type: 'authenticate', token: getAccessToken() }))
  current.onmessage = ({ data }) => {
    if (socket === current) handleMessage(JSON.parse(data))
  }
  current.onclose = ({ code }) => {
    if (socket === current) handleClose(code)
  }
}

function eventsUrl() {
  const url = new URL('/ws/events/', new URL(import.meta.env.VITE_API_BASE_URL, location.href))
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
  return url
}

function handleMessage(message: { type: string; event?: { type: string } }) {
  window.clearTimeout(watchdog)
  watchdog = window.setTimeout(sendPing, PING_EVERY_MS)
  if (message.type === 'ready') {
    failures = 0
    setStatus('live')
    emitLocally('resync')
  } else if (message.type === 'event' && message.event) {
    emitLocally(message.event.type)
  }
}

function sendPing() {
  socket?.send(JSON.stringify({ type: 'ping' }))
  watchdog = window.setTimeout(handleSilence, PONG_TIMEOUT_MS)
}

/** A broken network does not always close the socket, so stop waiting for it. */
function handleSilence() {
  dropSocket()
  retryLater()
}

async function handleClose(code: number) {
  window.clearTimeout(watchdog)
  socket = null
  if (code === NOT_AUTHENTICATED && failures === 0) {
    // Access tokens last 15 minutes, so this is routine. Use the shared refresh.
    failures = 1
    setStatus('reconnecting')
    const session = getSessionNumber()
    try {
      await refreshTokens()
    } catch {
      if (isStarted && session === getSessionNumber()) retryLater()
      return
    }
    if (isStarted && session === getSessionNumber()) void connect()
    return
  }
  if (code === ACCESS_CHANGED) onAccessChanged()
  retryLater()
}

function retryLater() {
  failures += 1
  setStatus(
    !navigator.onLine || failures >= FAILURES_BEFORE_OFFLINE ? 'offline' : 'reconnecting',
  )
  const limit = Math.min(MAX_DELAY_MS, 1000 * 2 ** (failures - 1))
  // Random, so that browsers do not all return at once after a server restart.
  const delay = limit * (0.5 + Math.random() / 2)
  window.clearTimeout(reconnectTimer)
  reconnectTimer = window.setTimeout(connect, delay)
}
