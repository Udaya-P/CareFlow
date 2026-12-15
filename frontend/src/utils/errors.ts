import { isAxiosError } from 'axios'

export interface SlotConflict {
  slot_id: string
  start_time: string
  end_time: string
  problem: string
}

export interface ApiError {
  /** The HTTP status, or null when the server could not be reached. */
  status: number | null
  message: string
  /** Messages for individual form fields, by the API's field name. */
  fields: Record<string, string>
  conflicts: SlotConflict[]
}

const GENERIC_MESSAGE = 'Something went wrong. Please try again.'

function firstMessage(value: unknown): string | null {
  if (typeof value === 'string') return value
  if (Array.isArray(value)) {
    for (const item of value) {
      const message = firstMessage(item)
      if (message) return message
    }
    return null
  }
  if (value && typeof value === 'object') return firstMessage(Object.values(value))
  return null
}

/** Turn any failure into text that is safe to show. Never shows server internals. */
export function toApiError(error: unknown): ApiError {
  const result: ApiError = { status: null, message: GENERIC_MESSAGE, fields: {}, conflicts: [] }
  if (!isAxiosError(error)) return result
  if (!error.response) {
    result.message = 'CareFlow could not be reached. Check your connection and try again.'
    return result
  }

  const { status } = error.response
  const body = (error.response.data ?? {}) as Record<string, unknown>
  const detail = typeof body.detail === 'string' ? body.detail : null
  result.status = status

  if (status === 400) {
    for (const [name, value] of Object.entries(body)) {
      const message = firstMessage(value)
      if (message && name !== 'detail') result.fields[name] = message
    }
    result.message =
      detail ?? result.fields.non_field_errors ?? 'Check the highlighted details and try again.'
  } else if (status === 401) {
    result.message = detail ?? 'Please log in again.'
  } else if (status === 403) {
    result.message = detail ?? 'You do not have permission to do this.'
  } else if (status === 404) {
    result.message = 'This was not found, or you no longer have access to it.'
  } else if (status === 409) {
    result.message = detail ?? 'This has changed since you opened it.'
    if (Array.isArray(body.conflicts)) result.conflicts = body.conflicts as SlotConflict[]
  } else if (status === 429) {
    const seconds = detail?.match(/(\d+) second/)?.[1]
    result.message = seconds
      ? `Too many attempts. Try again in ${seconds} seconds.`
      : 'Too many attempts. Wait a moment and try again.'
  } else if (status === 503 && detail) {
    result.message = detail
  }
  return result
}

