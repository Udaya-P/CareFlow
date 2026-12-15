// Every date and time is shown in the clinics' time zone, wherever the browser is.
// A "date" here is a plain YYYY-MM-DD string. It is never turned into a local
// Date object, because that can move it to the day before or after.

const TIME_ZONE = 'Asia/Kolkata'
const UTC_OFFSET = '+05:30' // India has no daylight saving time.

const isoDate = new Intl.DateTimeFormat('en-CA', { timeZone: TIME_ZONE })
const clock24 = new Intl.DateTimeFormat('en-GB', {
  timeZone: TIME_ZONE,
  hour: '2-digit',
  minute: '2-digit',
})
const clock = new Intl.DateTimeFormat('en-IN', {
  timeZone: TIME_ZONE,
  hour: 'numeric',
  minute: '2-digit',
})
const longDate = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'UTC',
  weekday: 'short',
  day: 'numeric',
  month: 'short',
  year: 'numeric',
})

export const today = () => isoDate.format(new Date())

/** The clinic's date for a timestamp. */
export const dateOf = (timestamp: string) => isoDate.format(new Date(timestamp))

/** The clinic's time for a timestamp, as HH:MM for a time input. */
export const timeOf = (timestamp: string) => clock24.format(new Date(timestamp))

export const formatTime = (timestamp: string) => clock.format(new Date(timestamp))

export const formatDate = (date: string) => longDate.format(new Date(`${date}T00:00:00Z`))

export const formatDateTime = (timestamp: string) =>
  `${formatDate(dateOf(timestamp))}, ${formatTime(timestamp)}`

export const formatTimeRange = (start: string, end: string) =>
  `${formatTime(start)} – ${formatTime(end)}`

export function addDays(date: string, days: number) {
  const result = new Date(`${date}T00:00:00Z`)
  result.setUTCDate(result.getUTCDate() + days)
  return result.toISOString().slice(0, 10)
}

/** Combine date and time inputs into a timestamp with the clinic's offset. */
export const toTimestamp = (date: string, time: string) => `${date}T${time}:00${UTC_OFFSET}`

export function groupByDate<T extends { start_time: string }>(items: T[]) {
  const groups = new Map<string, T[]>()
  for (const item of items) {
    const date = dateOf(item.start_time)
    groups.set(date, [...(groups.get(date) ?? []), item])
  }
  return [...groups]
}
