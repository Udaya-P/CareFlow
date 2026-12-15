import type { BulkSlotInput, ManagedSlot, Page } from '../types/api'
import apiClient from './apiClient'
import { withoutBlanks } from './clinicService'

export interface SlotFilters {
  date_from?: string
  date_to?: string
  is_active?: string
  is_booked?: string
  page_size?: number
}

export async function fetchSlots(filters: SlotFilters, signal?: AbortSignal) {
  const { data } = await apiClient.get<Page<ManagedSlot>>('/availability-slots/', {
    signal,
    params: withoutBlanks(filters),
  })
  return data
}

interface SlotTimes {
  start_time: string
  end_time: string
}

export async function createSlot(times: SlotTimes) {
  await apiClient.post('/availability-slots/', times)
}

export async function createSlots(input: BulkSlotInput) {
  const { data } = await apiClient.post<{ created: number }>(
    '/availability-slots/bulk/',
    input,
  )
  return data.created
}

export async function updateSlot(id: string, times: SlotTimes) {
  await apiClient.patch(`/availability-slots/${id}/`, times)
}

export async function setSlotActive(id: string, isActive: boolean) {
  await apiClient.post(`/availability-slots/${id}/${isActive ? 'reactivate' : 'deactivate'}/`)
}
