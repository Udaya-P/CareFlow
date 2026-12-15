import { useState } from 'react'
import ConfirmDialog from '../../components/common/ConfirmDialog'
import Textarea from '../../components/forms/Textarea'
import { useCurrentUser } from '../../context/auth'
import { useToast } from '../../context/toast'
import { useMutation } from '../../hooks/useMutation'
import { cancelAppointment } from '../../services/appointmentService'
import AppointmentSummary from './AppointmentSummary'
import type { AppointmentDialogProps } from './dialogTypes'

export default function CancelDialog({
  appointment,
  onClose,
  onChanged,
}: AppointmentDialogProps) {
  const isPatient = useCurrentUser().role === 'PATIENT'
  const [reason, setReason] = useState('')
  const [reasonError, setReasonError] = useState<string>()
  const { run, isPending, error } = useMutation()
  const showToast = useToast()

  const cancel = async () => {
    if (!isPatient && !reason.trim()) {
      setReasonError('Give a reason for cancelling.')
      return
    }
    const result = await run(() => cancelAppointment(appointment.id, reason))
    if (!result) return
    if (result.ok) {
      showToast('Appointment cancelled.')
    } else if (result.error.status === 409) {
      // Someone changed it first. Close, so the reloaded state is visible.
      showToast(result.error.message, 'error')
    } else {
      return
    }
    onClose()
    onChanged()
  }

  return (
    <ConfirmDialog
      title="Cancel this appointment?"
      confirmLabel="Cancel appointment"
      cancelLabel="Keep appointment"
      isDanger
      isPending={isPending}
      error={error}
      onConfirm={cancel}
      onClose={onClose}
    >
      <AppointmentSummary appointment={appointment} />
      <p className="text-slate-600">The time becomes free for other patients.</p>
      <Textarea
        label="Reason"
        isOptional={isPatient}
        maxLength={500}
        value={reason}
        error={reasonError ?? error?.fields.reason}
        onChange={(event) => {
          setReason(event.target.value)
          setReasonError(undefined)
        }}
      />
    </ConfirmDialog>
  )
}
