import ConfirmDialog from '../../components/common/ConfirmDialog'
import { useToast } from '../../context/toast'
import { useMutation } from '../../hooks/useMutation'
import { markNoShow } from '../../services/appointmentService'

interface Props {
  appointmentId: string
  patientName?: string
  onClose: () => void
  onChanged: () => void
}

export default function NoShowDialog({
  appointmentId,
  patientName = 'This patient',
  onClose,
  onChanged,
}: Props) {
  const { run, isPending, error } = useMutation()
  const showToast = useToast()

  const submit = async () => {
    const result = await run(() => markNoShow(appointmentId))
    if (!result) return
    if (result.ok) showToast(`${patientName} was marked as a no-show.`)
    else if (result.error.status === 409) showToast(result.error.message, 'error')
    else return
    onClose()
    onChanged()
  }

  return (
    <ConfirmDialog
      title="Mark as a no-show?"
      confirmLabel="Mark as no-show"
      isDanger
      isPending={isPending}
      error={error}
      onConfirm={submit}
      onClose={onClose}
    >
      <p>
        {patientName} will leave the queue and cannot check in or rejoin. This cannot be
        undone.
      </p>
    </ConfirmDialog>
  )
}
