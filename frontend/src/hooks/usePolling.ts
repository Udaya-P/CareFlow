import { useEffect, useRef } from 'react'

const INTERVAL_MS = 20_000

/**
 * Call `refresh` regularly while the tab is visible, and once when it becomes
 * visible again. Stops when disabled or unmounted, which includes logging out.
 */
export function usePolling(refresh: () => unknown, isEnabled = true) {
  const latestRefresh = useRef(refresh)
  useEffect(() => {
    latestRefresh.current = refresh
  })

  useEffect(() => {
    if (!isEnabled) return
    let timer: number | undefined
    const stop = () => window.clearInterval(timer)
    const start = () => {
      stop()
      timer = window.setInterval(() => latestRefresh.current(), INTERVAL_MS)
    }
    const handleVisibility = () => {
      if (document.hidden) {
        stop()
      } else {
        latestRefresh.current()
        start()
      }
    }
    if (!document.hidden) start()
    document.addEventListener('visibilitychange', handleVisibility)
    return () => {
      stop()
      document.removeEventListener('visibilitychange', handleVisibility)
    }
  }, [isEnabled])
}
