import { useState } from 'react'
import Button from '../../components/common/Button'
import ConfirmDialog from '../../components/common/ConfirmDialog'
import Dialog from '../../components/common/Dialog'
import StatusBadge from '../../components/common/StatusBadge'
import TokenTicket from '../../components/common/TokenTicket'
import { useToast } from '../../context/toast'
import { useMutation } from '../../hooks/useMutation'
import { checkIn } from '../../services/appointmentService'
import type { QueueEntry } from '../../types/api'
import { doctorName } from '../../utils/format'
import AppointmentSummary from './AppointmentSummary'
import type { AppointmentDialogProps } from './dialogTypes'

export default function CheckInDialog({
  appointment,
  onClose,
  onChanged,
}: AppointmentDialogProps) {
  const [entry, setEntry] = useState<QueueEntry | null>(null)
  const { run, isPending, error } = useMutation()
  const showToast = useToast()

  if (entry) {
    const finish = () => {
      onClose()
      onChanged()
    }
    return (
      <Dialog title={`${entry.patient?.name ?? 'Patient'} is checked in`} onClose={finish}>
        <TokenTicket token={entry.token_number} doctor={doctorName(entry.doctor)}>
          <p className="text-slate-600">
            {entry.department.name}, {entry.clinic.name}
          </p>
          <p>
            <StatusBadge status={entry.status} />
          </p>
          {entry.patients_ahead !== null && (
            <p className="text-slate-600">Patients ahead: {entry.patients_ahead}</p>
          )}
        </TokenTicket>
        <div className="mt-5 text-right">
          <Button onClick={finish}>Done</Button>
        </div>
      </Dialog>
    )
  }

  const submit = async () => {
    const result = await run(() => checkIn(appointment.id))
    if (!result) return
    if (result.ok) {
      setEntry(result.data)
    } else if (result.error.status === 409) {
      showToast(result.error.message, 'error')
      onClose()
      onChanged()
    }
  }

  return (
    <ConfirmDialog
      title="Check in this patient?"
      confirmLabel="Check in"
      isPending={isPending}
      error={error}
      onConfirm={submit}
      onClose={onClose}
    >
      <AppointmentSummary appointment={appointment} />
      <p className="text-slate-600">
        The patient joins the doctor&apos;s queue and gets the next token. This cannot be
        undone.
      </p>
    </ConfirmDialog>
  )
}
