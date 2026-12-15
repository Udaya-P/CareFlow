import type { AdminAnalytics, Analytics } from '../types/api'
import apiClient from './apiClient'
import { withoutBlanks } from './clinicService'

export interface PeriodFilters {
  date_from: string
  date_to: string
}

export interface AdminFilters extends PeriodFilters {
  clinic: string
  department: string
  doctor: string
}

export async function fetchDoctorAnalytics(filters: PeriodFilters, signal?: AbortSignal) {
  const { data } = await apiClient.get<Analytics>('/analytics/doctor/', {
    signal,
    params: withoutBlanks(filters),
  })
  return data
}

export async function fetchAdminAnalytics(filters: AdminFilters, signal?: AbortSignal) {
  const { data } = await apiClient.get<AdminAnalytics>('/analytics/admin/', {
    signal,
    params: withoutBlanks(filters),
  })
  return data
}
