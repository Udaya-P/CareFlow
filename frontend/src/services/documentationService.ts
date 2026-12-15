import type { AISummary, Page } from '../types/api'
import apiClient from './apiClient'

export async function fetchSummaries(recordId: string, signal?: AbortSignal) {
  const { data } = await apiClient.get<Page<AISummary>>(
    `/medical-records/${recordId}/ai-summaries/`,
    { signal, params: { page_size: 100 } },
  )
  return data
}

/** Starts the agent. The result arrives later. */
export async function generateSummary(recordId: string) {
  await apiClient.post(`/medical-records/${recordId}/ai-summaries/`)
}

export async function updateSummary(id: string, text: string) {
  await apiClient.patch(`/ai-summaries/${id}/`, { summary_text: text })
}

export async function reviewSummary(id: string, decision: 'approve' | 'reject') {
  await apiClient.post(`/ai-summaries/${id}/${decision}/`)
}
