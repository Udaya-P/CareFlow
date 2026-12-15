import { useCallback, useRef, useState } from 'react'
import { toApiError, type ApiError } from '../utils/errors'

type Outcome<T> = { ok: true; data: T } | { ok: false; error: ApiError }

/** Run one change at a time, so a double click cannot submit twice. */
export function useMutation() {
  const [isPending, setIsPending] = useState(false)
  const [error, setError] = useState<ApiError | null>(null)
  const isRunning = useRef(false)

  const run = useCallback(async <T>(change: () => Promise<T>): Promise<Outcome<T> | null> => {
    if (isRunning.current) return null
    isRunning.current = true
    setIsPending(true)
    setError(null)
    try {
      return { ok: true, data: await change() }
    } catch (failure) {
      const apiError = toApiError(failure)
      setError(apiError)
      return { ok: false, error: apiError }
    } finally {
      isRunning.current = false
      setIsPending(false)
    }
  }, [])

  return { run, isPending, error, clearError: useCallback(() => setError(null), []) }
}
