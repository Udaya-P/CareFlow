import { useState, type SubmitEvent } from 'react'
import Button from '../../components/common/Button'
import Dialog from '../../components/common/Dialog'
import ErrorMessage from '../../components/common/ErrorMessage'
import Input from '../../components/forms/Input'
import { useToast } from '../../context/toast'
import { useMutation } from '../../hooks/useMutation'
import { createSlot, setSlotActive, updateSlot } from '../../services/slotService'
import type { ManagedSlot } from '../../types/api'
import { dateOf, timeOf, today, toTimestamp } from '../../utils/dates'

interface Props {
  /** Leave out to create a slot. */
  slot?: ManagedSlot
  defaultDate: string
  onClose: () => void
  onChanged: () => void
}

export default function SlotDialog({ slot, defaultDate, onClose, onChanged }: Props) {
  const [date, setDate] = useState(slot ? dateOf(slot.start_time) : defaultDate)
  const [start, setStart] = useState(slot ? timeOf(slot.start_time) : '09:00')
  const [end, setEnd] = useState(slot ? timeOf(slot.end_time) : '09:30')
  const { run, isPending, error } = useMutation()
  const showToast = useToast()
  const isInactive = slot?.is_active === false

  const finish = async (change: () => Promise<void>, message: string) => {
    const result = await run(change)
    if (!result) return
    if (result.ok) {
      showToast(message)
      onClose()
    }
    // After a conflict, the list behind the dialog may be out of date too.
    if (result.ok || result.error.status === 409) onChanged()
  }

  const save = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault()
    const times = { start_time: toTimestamp(date, start), end_time: toTimestamp(date, end) }
    if (slot) void finish(() => updateSlot(slot.id, times), 'Slot changed.')
    else void finish(() => createSlot(times), 'Slot added.')
  }

  return (
    <Dialog
      title={slot ? (isInactive ? 'Inactive slot' : 'Change slot') : 'Add a slot'}
      onClose={onClose}
      isBusy={isPending}
    >
      <form onSubmit={save} className="space-y-5">
        {error && <ErrorMessage error={error} />}
        {isInactive && (
          <p className="text-slate-600">
            Patients cannot book this slot. Reactivate it before changing its times.
          </p>
        )}
        <Input
          label="Date"
          type="date"
          min={today()}
          value={date}
          disabled={isInactive}
          required
          onChange={(event) => setDate(event.target.value)}
        />
        <div className="grid grid-cols-2 gap-4">
          <Input
            label="Start"
            type="time"
            value={start}
            disabled={isInactive}
            required
            error={error?.fields.start_time}
            onChange={(event) => setStart(event.target.value)}
          />
          <Input
            label="End"
            type="time"
            value={end}
            disabled={isInactive}
            required
            error={error?.fields.end_time}
            onChange={(event) => setEnd(event.target.value)}
          />
        </div>
        <p className="text-sm text-slate-600">A slot lasts 10 to 120 minutes.</p>
        <div className="flex flex-wrap justify-end gap-3">
          {slot && (
            <Button
              variant={isInactive ? 'primary' : 'secondary'}
              disabled={isPending}
              onClick={() =>
                finish(
                  () => setSlotActive(slot.id, isInactive),
                  isInactive ? 'Slot reactivated.' : 'Slot deactivated.',
                )
              }
            >
              {isInactive ? 'Reactivate' : 'Deactivate'}
            </Button>
          )}
          {!isInactive && (
            <Button type="submit" isLoading={isPending}>
              {slot ? 'Save times' : 'Add slot'}
            </Button>
          )}
        </div>
      </form>
    </Dialog>
  )
}
