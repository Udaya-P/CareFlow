import { useCallback, useEffect, useRef, useState } from 'react'
import { toApiError, type ApiError } from '../utils/errors'

interface Result<T> {
  key: string | null
  data?: T
  error?: ApiError
}

/**
 * Load data when the component mounts and whenever `key` changes. The key must
 * describe everything the request depends on. Pass null to load nothing.
 * A newer request cancels the previous one, so old results never appear.
 */
export function useApi<T>(key: string | null, load: (signal: AbortSignal) => Promise<T>) {
  const [result, setResult] = useState<Result<T>>({ key: null })
  const [isFetching, setIsFetching] = useState(false)
  const latestLoad = useRef(load)
  const controller = useRef<AbortController | null>(null)

  useEffect(() => {
    latestLoad.current = load
  })

  const reload = useCallback(async () => {
    if (key === null) return
    controller.current?.abort()
    const current = new AbortController()
    controller.current = current
    setIsFetching(true)
    try {
      const data = await latestLoad.current(current.signal)
      if (!current.signal.aborted) setResult({ key, data })
    } catch (error) {
      // Keep what is on screen if only the refresh failed.
      if (!current.signal.aborted) {
        setResult((previous) => ({
          key,
          data: previous.key === key ? previous.data : undefined,
          error: toApiError(error),
        }))
      }
    } finally {
      if (controller.current === current) setIsFetching(false)
    }
  }, [key])

  useEffect(() => {
    void reload()
    return () => controller.current?.abort()
  }, [reload])

  const isCurrent = result.key === key
  return {
    data: isCurrent ? result.data : undefined,
    error: isCurrent ? result.error : undefined,
    isFetching,
    reload,
  }
}
