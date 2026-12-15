import { useState } from 'react'
import Button from '../../components/common/Button'
import { useCurrentUser } from '../../context/auth'
import { useToast } from '../../context/toast'
import { useMutation } from '../../hooks/useMutation'
import { confirmAppointment } from '../../services/appointmentService'
import type { Appointment } from '../../types/api'
import { canChange, canCheckIn, canConfirm, canMarkNoShow } from '../../utils/eligibility'
import CancelDialog from './CancelDialog'
import CheckInDialog from './CheckInDialog'
import NoShowDialog from './NoShowDialog'
import RescheduleDialog from './RescheduleDialog'

interface Props {
  appointment: Appointment
  /** Called after any change, or when the appointment turned out to be stale. */
  onChanged: (replacement?: Appointment) => void
}

/** The actions the user's role may take on an appointment in its current state. */
export default function AppointmentActions({ appointment, onChanged }: Props) {
  const { role } = useCurrentUser()
  const isStaff = role === 'RECEPTIONIST' || role === 'ADMIN'
  const [openDialog, setOpenDialog] = useState<
    'cancel' | 'reschedule' | 'check-in' | 'no-show' | null
  >(null)
  const showToast = useToast()
  const confirmation = useMutation()

  const confirm = async () => {
    const result = await confirmation.run(() => confirmAppointment(appointment.id))
    if (!result) return
    if (result.ok) showToast('Appointment confirmed.')
    else showToast(result.error.message, 'error')
    onChanged()
  }

  const dialogProps = { appointment, onClose: () => setOpenDialog(null), onChanged }

  return (
    <>
      <div className="flex flex-wrap gap-2">
        {isStaff && canConfirm(appointment) && (
          <Button size="small" onClick={confirm} isLoading={confirmation.isPending}>
            Confirm
          </Button>
        )}
        {isStaff && canCheckIn(appointment) && (
          <Button size="small" onClick={() => setOpenDialog('check-in')}>
            Check in
          </Button>
        )}
        {role !== 'DOCTOR' && canChange(appointment) && (
          <>
            <Button
              variant="secondary"
              size="small"
              onClick={() => setOpenDialog('reschedule')}
            >
              Reschedule
            </Button>
            <Button variant="secondary" size="small" onClick={() => setOpenDialog('cancel')}>
              Cancel
            </Button>
          </>
        )}
        {isStaff && canMarkNoShow(appointment) && (
          <Button variant="secondary" size="small" onClick={() => setOpenDialog('no-show')}>
            No-show
          </Button>
        )}
      </div>
      {openDialog === 'cancel' && <CancelDialog {...dialogProps} />}
      {openDialog === 'reschedule' && <RescheduleDialog {...dialogProps} />}
      {openDialog === 'check-in' && <CheckInDialog {...dialogProps} />}
      {openDialog === 'no-show' && (
        <NoShowDialog
          appointmentId={appointment.id}
          patientName={appointment.patient?.name}
          onClose={dialogProps.onClose}
          onChanged={onChanged}
        />
      )}
    </>
  )
}
