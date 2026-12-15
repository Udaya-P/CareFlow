import type { Notification, Page } from '../types/api'
import apiClient from './apiClient'
import { withoutBlanks } from './clinicService'
import { emitLocally } from './realtime'

export async function fetchNotifications(
  filters: { is_read?: string; page?: number; page_size?: number },
  signal?: AbortSignal,
) {
  const { data } = await apiClient.get<Page<Notification>>('/notifications/', {
    signal,
    params: withoutBlanks(filters),
  })
  return data
}

export async function countUnread(signal?: AbortSignal) {
  const { data } = await apiClient.get<{ unread_count: number }>(
    '/notifications/unread-count/',
    { signal },
  )
  return data.unread_count
}

export async function markRead(id: string) {
  await apiClient.post(`/notifications/${id}/mark-read/`)
  emitLocally('notification.updated')
}

export async function markAllRead() {
  await apiClient.post('/notifications/mark-all-read/')
  emitLocally('notification.updated')
}
