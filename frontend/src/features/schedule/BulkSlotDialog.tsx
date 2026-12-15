import { X } from 'lucide-react'
import { useRef, useState, type SubmitEvent } from 'react'
import Button from '../../components/common/Button'
import Dialog from '../../components/common/Dialog'
import ErrorMessage from '../../components/common/ErrorMessage'
import Input from '../../components/forms/Input'
import Select from '../../components/forms/Select'
import { useToast } from '../../context/toast'
import { useMutation } from '../../hooks/useMutation'
import { createSlots } from '../../services/slotService'
import type { Weekday } from '../../types/api'
import { addDays, today } from '../../utils/dates'

const WEEKDAYS: [Weekday, string][] = [
  ['MON', 'Mon'],
  ['TUE', 'Tue'],
  ['WED', 'Wed'],
  ['THU', 'Thu'],
  ['FRI', 'Fri'],
  ['SAT', 'Sat'],
  ['SUN', 'Sun'],
]
const DURATIONS = [10, 15, 20, 30, 45, 60, 90, 120]
const MAX_SESSIONS = 6

interface Session {
  key: number
  start_time: string
  end_time: string
}

export default function BulkSlotDialog({
  onClose,
  onChanged,
}: {
  onClose: () => void
  onChanged: () => void
}) {
  const [startDate, setStartDate] = useState(addDays(today(), 1))
  const [endDate, setEndDate] = useState(addDays(today(), 7))
  const [weekdays, setWeekdays] = useState<Weekday[]>(['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'])
  const [sessions, setSessions] = useState<Session[]>([
    { key: 1, start_time: '09:00', end_time: '12:00' },
    { key: 2, start_time: '14:00', end_time: '17:00' },
  ])
  const nextKey = useRef(3)
  const [duration, setDuration] = useState(30)
  const { run, isPending, error } = useMutation()
  const showToast = useToast()

  const changeSession = (key: number, change: Partial<Session>) =>
    setSessions((current) =>
      current.map((session) => (session.key === key ? { ...session, ...change } : session)),
    )

  const submit = async (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault()
    const result = await run(() =>
      createSlots({
        start_date: startDate,
        end_date: endDate,
        weekdays,
        slot_duration_minutes: duration,
        sessions: sessions.map(({ start_time, end_time }) => ({ start_time, end_time })),
      }),
    )
    if (!result?.ok) return
    showToast(`${result.data} slots added.`)
    onClose()
    onChanged()
  }

  return (
    <Dialog title="Add several days" onClose={onClose} isBusy={isPending}>
      <form onSubmit={submit} className="space-y-6">
        {error && <ErrorMessage error={error} />}
        <div className="grid grid-cols-2 gap-4">
          <Input
            label="First day"
            type="date"
            min={today()}
            value={startDate}
            required
            error={error?.fields.start_date}
            onChange={(event) => setStartDate(event.target.value)}
          />
          <Input
            label="Last day"
            type="date"
            min={startDate}
            value={endDate}
            required
            error={error?.fields.end_date}
            onChange={(event) => setEndDate(event.target.value)}
          />
        </div>
        <fieldset>
          <legend className="mb-2 text-sm font-medium text-slate-700">Days of the week</legend>
          <div className="flex flex-wrap gap-x-5 gap-y-2">
            {WEEKDAYS.map(([day, label]) => (
              <label key={day} className="flex min-h-8 items-center gap-2">
                <input
                  type="checkbox"
                  checked={weekdays.includes(day)}
                  onChange={(event) =>
                    setWeekdays((current) =>
                      event.target.checked
                        ? [...current, day]
                        : current.filter((other) => other !== day),
                    )
                  }
                  className="size-5 accent-teal-700"
                />
                {label}
              </label>
            ))}
          </div>
          {(weekdays.length === 0 || error?.fields.weekdays) && (
            <p className="mt-2 text-sm text-red-700">
              {error?.fields.weekdays ?? 'Choose at least one day.'}
            </p>
          )}
        </fieldset>
        <fieldset className="space-y-3">
          <legend className="mb-2 text-sm font-medium text-slate-700">Daily sessions</legend>
          {sessions.map(({ key, start_time, end_time }, index) => (
            <div key={key} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] items-end gap-2">
              <Input
                label={`Session ${index + 1} start`}
                type="time"
                value={start_time}
                required
                onChange={(event) => changeSession(key, { start_time: event.target.value })}
              />
              <Input
                label={`Session ${index + 1} end`}
                type="time"
                value={end_time}
                required
                onChange={(event) => changeSession(key, { end_time: event.target.value })}
              />
              <Button
                variant="ghost"
                disabled={sessions.length === 1}
                aria-label={`Remove session ${index + 1}`}
                onClick={() =>
                  setSessions((current) => current.filter((session) => session.key !== key))
                }
              >
                <X aria-hidden className="size-5" />
              </Button>
            </div>
          ))}
          {error?.fields.sessions && (
            <p className="text-sm text-red-700">{error.fields.sessions}</p>
          )}
          {sessions.length < MAX_SESSIONS && (
            <Button
              variant="secondary"
              size="small"
              onClick={() =>
                setSessions((current) => [
                  ...current,
                  { key: nextKey.current++, start_time: '18:00', end_time: '20:00' },
                ])
              }
            >
              Add a session
            </Button>
          )}
        </fieldset>
        <Select
          label="Slot length"
          value={duration}
          error={error?.fields.slot_duration_minutes}
          onChange={(event) => setDuration(Number(event.target.value))}
        >
          {DURATIONS.map((minutes) => (
            <option key={minutes} value={minutes}>
              {minutes} minutes
            </option>
          ))}
        </Select>
        <p className="text-sm text-slate-600">
          Up to 31 days and 500 slots at once. If any slot overlaps one you already have, none
          are added.
        </p>
        <div className="flex justify-end gap-3">
          <Button variant="secondary" onClick={onClose} disabled={isPending}>
            Go back
          </Button>
          <Button type="submit" isLoading={isPending} disabled={weekdays.length === 0}>
            Add slots
          </Button>
        </div>
      </form>
    </Dialog>
  )
}
