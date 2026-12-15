import { useState } from 'react'
import ConfirmDialog from '../../components/common/ConfirmDialog'
import Textarea from '../../components/forms/Textarea'
import { useCurrentUser } from '../../context/auth'
import { useToast } from '../../context/toast'
import { useMutation } from '../../hooks/useMutation'
import { rescheduleAppointment } from '../../services/appointmentService'
import type { FreeSlot } from '../../types/api'
import { formatDateTime } from '../../utils/dates'
import { doctorName } from '../../utils/format'
import AppointmentSummary from './AppointmentSummary'
import SlotPicker from './SlotPicker'
import type { AppointmentDialogProps } from './dialogTypes'

export default function RescheduleDialog({
  appointment,
  onClose,
  onChanged,
}: AppointmentDialogProps) {
  const isPatient = useCurrentUser().role === 'PATIENT'
  const [slot, setSlot] = useState<FreeSlot | null>(null)
  const [reason, setReason] = useState('')
  const [problem, setProblem] = useState<{ slot?: string; reason?: string }>({})
  const [version, setVersion] = useState(0)
  const [isStale, setIsStale] = useState(false)
  const { run, isPending, error } = useMutation()
  const showToast = useToast()

  const close = () => {
    onClose()
    if (isStale) onChanged()
  }

  const reschedule = async () => {
    if (!slot || (!isPatient && !reason.trim())) {
      setProblem({
        slot: slot ? undefined : 'Choose a new time.',
        reason: isPatient || reason.trim() ? undefined : 'Give a reason for rescheduling.',
      })
      return
    }
    const result = await run(() => rescheduleAppointment(appointment.id, slot.id, reason))
    if (!result) return
    if (result.ok) {
      showToast(`Moved to ${formatDateTime(result.data.start_time)}.`)
      onClose()
      onChanged(result.data)
    } else if (result.error.status === 409 || result.error.status === 404) {
      // The time was taken. The original appointment has not changed.
      setSlot(null)
      setVersion((current) => current + 1)
      setIsStale(true)
    }
  }

  return (
    <ConfirmDialog
      title="Reschedule appointment"
      confirmLabel="Move appointment"
      isPending={isPending}
      error={error}
      onConfirm={reschedule}
      onClose={close}
    >
      <AppointmentSummary appointment={appointment} />
      <p className="text-slate-600">
        Choose another time with {doctorName(appointment.doctor)}. The clinic will need to
        confirm the new time.
      </p>
      <div className="py-2">
        <SlotPicker
          doctorId={appointment.doctor.id}
          selected={slot}
          version={version}
          onSelect={(chosen) => {
            setSlot(chosen)
            setProblem((current) => ({ ...current, slot: undefined }))
          }}
        />
        {problem.slot && (
          <p role="alert" className="mt-2 text-sm text-red-700">
            {problem.slot}
          </p>
        )}
      </div>
      {slot && (
        <p className="font-medium text-slate-900">
          New time: {formatDateTime(slot.start_time)}
        </p>
      )}
      <Textarea
        label="Reason"
        isOptional={isPatient}
        maxLength={500}
        value={reason}
        error={problem.reason ?? error?.fields.reason}
        onChange={(event) => {
          setReason(event.target.value)
          setProblem((current) => ({ ...current, reason: undefined }))
        }}
      />
    </ConfirmDialog>
  )
}
