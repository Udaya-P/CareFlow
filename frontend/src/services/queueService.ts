import type { Page, QueueEntry } from '../types/api'
import apiClient from './apiClient'
import { withoutBlanks } from './clinicService'

export interface QueueFilters {
  date?: string
  clinic?: string
  department?: string
  doctor?: string
  status?: string
  page?: number
  page_size?: number
}

export async function fetchQueue(filters: QueueFilters, signal?: AbortSignal) {
  const { data } = await apiClient.get<Page<QueueEntry>>('/queue/', {
    signal,
    params: withoutBlanks(filters),
  })
  return data
}

/** The exact number of matches, without loading them. */
export async function countQueue(filters: QueueFilters, signal?: AbortSignal) {
  return (await fetchQueue({ ...filters, page_size: 1 }, signal)).count
}

export async function fetchQueueEntry(id: string, signal?: AbortSignal) {
  const { data } = await apiClient.get<QueueEntry>(`/queue/${id}/`, { signal })
  return data
}

export type QueueAction =
  | 'call'
  | 'skip'
  | 'rejoin'
  | 'start-consultation'
  | 'complete-consultation'

export async function runQueueAction(id: string, action: QueueAction) {
  const { data } = await apiClient.post<QueueEntry>(`/queue/${id}/${action}/`)
  return data
}

/** Doctors leave out the doctor ID, because they can only use their own queue. */
export async function callNext(doctorId?: string) {
  const { data } = await apiClient.post<QueueEntry>(
    '/queue/call-next/',
    doctorId ? { doctor: doctorId } : {},
  )
  return data
}
