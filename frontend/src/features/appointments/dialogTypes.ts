import type { Appointment } from '../../types/api'

export interface AppointmentDialogProps {
  appointment: Appointment
  onClose: () => void
  onChanged: (replacement?: Appointment) => void
}
