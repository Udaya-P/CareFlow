import type { Appointment, Page, QueueEntry } from '../types/api'
import apiClient from './apiClient'
import { withoutBlanks } from './clinicService'

export interface AppointmentFilters {
  status?: string
  date_from?: string
  date_to?: string
  clinic?: string
  doctor?: string
  page?: number
  page_size?: number
}

export async function fetchAppointments(filters: AppointmentFilters, signal?: AbortSignal) {
  const { data } = await apiClient.get<Page<Appointment>>('/appointments/', {
    signal,
    params: withoutBlanks(filters),
  })
  return data
}

/** The exact number of matches, without loading them. */
export async function countAppointments(filters: AppointmentFilters, signal?: AbortSignal) {
  return (await fetchAppointments({ ...filters, page_size: 1 }, signal)).count
}

export async function fetchAppointment(id: string, signal?: AbortSignal) {
  const { data } = await apiClient.get<Appointment>(`/appointments/${id}/`, { signal })
  return data
}

export async function bookAppointment(slotId: string, reason: string) {
  const { data } = await apiClient.post<Appointment>('/appointments/', {
    slot_id: slotId,
    reason,
  })
  return data
}

export async function confirmAppointment(id: string) {
  await apiClient.post(`/appointments/${id}/confirm/`)
}

export async function cancelAppointment(id: string, reason: string) {
  await apiClient.post(`/appointments/${id}/cancel/`, { reason })
}

export async function rescheduleAppointment(id: string, newSlotId: string, reason: string) {
  const { data } = await apiClient.post<{ appointment: Appointment }>(
    `/appointments/${id}/reschedule/`,
    { new_slot_id: newSlotId, reason },
  )
  return data.appointment
}

export async function checkIn(id: string) {
  const { data } = await apiClient.post<{ queue_entry: QueueEntry }>(
    `/appointments/${id}/check-in/`,
  )
  return data.queue_entry
}

export async function markNoShow(id: string) {
  await apiClient.post(`/appointments/${id}/no-show/`)
}
