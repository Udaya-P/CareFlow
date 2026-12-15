// Decides which buttons to show. The backend checks every rule again.

import type { Appointment, AppointmentStatus } from '../types/api'
import { dateOf, today } from './dates'

const NO_SHOW_GRACE_MS = 15 * 60 * 1000

const isBeforeVisit = (status: AppointmentStatus) =>
  status === 'BOOKED' || status === 'CONFIRMED'

export const hasStarted = (startTime: string) => Date.parse(startTime) <= Date.now()

export const canConfirm = ({ status, start_time }: Appointment) =>
  status === 'BOOKED' && !hasStarted(start_time)

/** The same rule applies to cancelling and rescheduling. */
export const canChange = ({ status, start_time }: Appointment) =>
  isBeforeVisit(status) && !hasStarted(start_time)

export const canCheckIn = ({ status, start_time }: Appointment) =>
  isBeforeVisit(status) && dateOf(start_time) === today()

export const isPastNoShowGrace = (startTime: string) =>
  Date.now() >= Date.parse(startTime) + NO_SHOW_GRACE_MS

export const canMarkNoShow = ({ status, start_time }: Appointment) =>
  (isBeforeVisit(status) || status === 'CHECKED_IN') && isPastNoShowGrace(start_time)
