import { useCallback, useEffect, useRef } from 'react'
import { subscribeToEvents } from '../services/realtime'
import { useLiveStatus } from './useLiveStatus'
import { usePolling } from './usePolling'

// The starts of the event types in apps/realtime/events.py.
export const APPOINTMENT_EVENTS = ['appointment.', 'consultation.']
export const QUEUE_EVENTS = [
  'queue.',
  'consultation.',
  'appointment.checked_in',
  'appointment.no_show',
]
export const VISIT_EVENTS = ['appointment.', 'queue.', 'consultation.']
export const NOTIFICATION_EVENTS = ['notification.']
export const DOCUMENTATION_EVENTS = ['documentation.']
export const COMPLETED_VISIT_EVENTS = ['consultation.completed']

interface Options {
  /** Wait, for example while a form has unsaved changes. */
  isPaused?: boolean
  /** Poll while there is no live connection. */
  canPoll?: boolean
  /** How long to collect events before loading once. */
  delay?: number
}

/**
 * Load data again when one of the events arrives, and after every reconnection.
 * Events that arrive together, or during a load, cause one more load. Nothing
 * loads while the tab is hidden or paused: it catches up afterwards.
 */
export function useLiveReload(
  reload: () => Promise<unknown>,
  events: string[],
  { isPaused = false, canPoll = true, delay = 400 }: Options = {},
) {
  const isLive = useLiveStatus() === 'live'
  const latest = useRef({ reload, events, isPaused, delay })
  const state = useRef({ isStale: false, isLoading: false, timer: 0 })

  useEffect(() => {
    latest.current = { reload, events, isPaused, delay }
  })

  const load = useCallback(async () => {
    const current = state.current
    window.clearTimeout(current.timer)
    current.timer = 0
    current.isStale = true
    if (current.isLoading) return
    current.isLoading = true
    // Again if something changed during the load.
    while (current.isStale && !document.hidden && !latest.current.isPaused) {
      current.isStale = false
      await latest.current.reload()
    }
    current.isLoading = false
  }, [])

  useEffect(() => {
    const current = state.current
    const unsubscribe = subscribeToEvents((type) => {
      const isRelevant =
        type === 'resync' || latest.current.events.some((start) => type.startsWith(start))
      if (isRelevant && !current.timer) {
        current.timer = window.setTimeout(load, latest.current.delay)
      }
    })
    const catchUp = () => {
      if (!document.hidden && current.isStale) void load()
    }
    document.addEventListener('visibilitychange', catchUp)
    return () => {
      unsubscribe()
      document.removeEventListener('visibilitychange', catchUp)
      window.clearTimeout(current.timer)
      current.timer = 0
      current.isStale = false
    }
  }, [load])

  useEffect(() => {
    if (!isPaused && state.current.isStale) void load()
  }, [isPaused, load])

  usePolling(load, canPoll && !isLive)
}
