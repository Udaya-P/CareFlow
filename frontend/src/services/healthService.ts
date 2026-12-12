import { isAxiosError } from 'axios'
import apiClient from './apiClient'

export type BackendStatus = 'connected' | 'database-unavailable' | 'unreachable'

interface HealthResponse {
  status: string
  service: string
  database: string
}

export async function fetchBackendStatus(): Promise<BackendStatus> {
  try {
    const { data } = await apiClient.get<HealthResponse>('/health/')
    return data.status === 'healthy' ? 'connected' : 'unreachable'
  } catch (error) {
    // A 503 means Django answered but could not reach PostgreSQL.
    if (isAxiosError(error) && error.response?.status === 503) {
      return 'database-unavailable'
    }
    return 'unreachable'
  }
}
