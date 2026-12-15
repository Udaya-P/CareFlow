import type { ReactNode } from 'react'
import type { ApiError } from '../../utils/errors'
import ErrorMessage from './ErrorMessage'
import Skeleton from './Skeleton'

interface Props<T> {
  data: T | undefined
  error: ApiError | undefined
  onRetry: () => void
  skeletonRows?: number
  children: (data: T) => ReactNode
}

/** Shows the loading, error or loaded state of a useApi result. */
export default function AsyncContent<T>({
  data,
  error,
  onRetry,
  skeletonRows,
  children,
}: Props<T>) {
  return (
    <>
      {error && (
        <div className="mb-4">
          <ErrorMessage error={error} onRetry={onRetry} />
        </div>
      )}
      {data !== undefined ? children(data) : !error && <Skeleton rows={skeletonRows} />}
    </>
  )
}
