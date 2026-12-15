import type { ApiError } from '../../utils/errors'
import { formatDateTime } from '../../utils/dates'
import Button from './Button'

interface Props {
  error: ApiError
  onRetry?: () => void
}

export default function ErrorMessage({ error, onRetry }: Props) {
  return (
    <div
      role="alert"
      className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-red-900"
    >
      <p>{error.message}</p>
      {error.conflicts.length > 0 && (
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
          {error.conflicts.map((conflict) => (
            <li key={conflict.slot_id}>
              {formatDateTime(conflict.start_time)}: {conflict.problem}
            </li>
          ))}
        </ul>
      )}
      {onRetry && (
        <Button variant="secondary" size="small" onClick={onRetry} className="mt-3">
          Try again
        </Button>
      )}
    </div>
  )
}
