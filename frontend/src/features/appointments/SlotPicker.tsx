import { ChevronLeft, ChevronRight } from 'lucide-react'
import { useState } from 'react'
import AsyncContent from '../../components/common/AsyncContent'
import Button from '../../components/common/Button'
import EmptyState from '../../components/common/EmptyState'
import { useApi } from '../../hooks/useApi'
import { fetchFreeSlots } from '../../services/clinicService'
import type { FreeSlot } from '../../types/api'
import { addDays, formatDate, formatTime, groupByDate, today } from '../../utils/dates'

const DAYS_SHOWN = 14

interface Props {
  doctorId: string
  selected: FreeSlot | null
  onSelect: (slot: FreeSlot | null) => void
  /** Change this to load the slots again, for example after a conflict. */
  version?: number
}

/** Shows only the slots the backend reports as free. */
export default function SlotPicker({ doctorId, selected, onSelect, version = 0 }: Props) {
  const [from, setFrom] = useState(today)
  const [chosenDate, setChosenDate] = useState<string | null>(null)
  const to = addDays(from, DAYS_SHOWN - 1)
  const slots = useApi(`free-slots:${doctorId}:${from}:${version}`, (signal) =>
    fetchFreeSlots(doctorId, { date_from: from, date_to: to }, signal),
  )

  const move = (days: number) => {
    setFrom(addDays(from, days))
    setChosenDate(null)
    onSelect(null)
  }

  return (
    <div>
      <div className="mb-4 flex items-center justify-between gap-2">
        <Button
          variant="secondary"
          size="small"
          aria-label="Earlier dates"
          disabled={from <= today()}
          onClick={() => move(-DAYS_SHOWN)}
        >
          <ChevronLeft aria-hidden className="size-4" />
        </Button>
        <p className="text-center text-sm text-slate-600">
          {formatDate(from)} to {formatDate(to)}
        </p>
        <Button
          variant="secondary"
          size="small"
          aria-label="Later dates"
          onClick={() => move(DAYS_SHOWN)}
        >
          <ChevronRight aria-hidden className="size-4" />
        </Button>
      </div>
      <AsyncContent
        data={slots.data}
        error={slots.error}
        onRetry={slots.reload}
        skeletonRows={2}
      >
        {(freeSlots) => {
          const days = groupByDate(freeSlots)
          if (days.length === 0) {
            return (
              <EmptyState title="No free times in these two weeks">
                Try later dates or another doctor.
              </EmptyState>
            )
          }
          const [date, times] = days.find(([day]) => day === chosenDate) ?? days[0]
          return (
            <div className="space-y-5">
              <fieldset className="min-w-0">
                <legend className="mb-2 text-sm font-medium text-slate-700">Date</legend>
                <div className="flex gap-2 overflow-x-auto p-1">
                  {days.map(([day]) => (
                    <ChoiceButton
                      key={day}
                      isSelected={day === date}
                      onClick={() => {
                        setChosenDate(day)
                        onSelect(null)
                      }}
                    >
                      {formatDate(day).replace(/ \d{4}$/, '')}
                    </ChoiceButton>
                  ))}
                </div>
              </fieldset>
              <fieldset className="min-w-0">
                <legend className="mb-2 text-sm font-medium text-slate-700">
                  Time on {formatDate(date)}
                </legend>
                <div className="flex flex-wrap gap-2">
                  {times.map((slot) => (
                    <ChoiceButton
                      key={slot.id}
                      isSelected={slot.id === selected?.id}
                      onClick={() => onSelect(slot)}
                    >
                      {formatTime(slot.start_time)}
                    </ChoiceButton>
                  ))}
                </div>
              </fieldset>
            </div>
          )
        }}
      </AsyncContent>
    </div>
  )
}

interface ChoiceProps {
  isSelected: boolean
  onClick: () => void
  children: string
}

function ChoiceButton({ isSelected, onClick, children }: ChoiceProps) {
  return (
    <button
      type="button"
      aria-pressed={isSelected}
      onClick={onClick}
      className={`min-h-11 shrink-0 rounded-lg border px-4 font-medium whitespace-nowrap ${
        isSelected
          ? 'border-teal-700 bg-teal-700 text-white'
          : 'border-slate-300 bg-white hover:border-teal-700'
      }`}
    >
      {children}
    </button>
  )
}
