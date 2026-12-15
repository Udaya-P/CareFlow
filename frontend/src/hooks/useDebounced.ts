import { useEffect, useState } from 'react'

/** The value once it has stopped changing, to avoid a request per keystroke. */
export function useDebounced<T>(value: T, delay = 300) {
  const [settled, setSettled] = useState(value)
  useEffect(() => {
    const timer = window.setTimeout(() => setSettled(value), delay)
    return () => window.clearTimeout(timer)
  }, [value, delay])
  return settled
}
