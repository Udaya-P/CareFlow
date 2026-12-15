import type { Clinic, Department, Doctor, FreeSlot, Page } from '../types/api'
import apiClient from './apiClient'

export interface DoctorFilters {
  clinic?: string
  department?: string
  specialization?: string
  is_available?: string
  search?: string
  page?: number
  page_size?: number
}

export async function fetchClinics(signal?: AbortSignal) {
  const { data } = await apiClient.get<Page<Clinic>>('/clinics/', { signal })
  return data.results
}

export async function fetchDepartments(clinicId: string, signal?: AbortSignal) {
  const { data } = await apiClient.get<Page<Department>>(
    `/clinics/${clinicId}/departments/`,
    { signal, params: { page_size: 100 } },
  )
  return data.results
}

export async function fetchDoctors(filters: DoctorFilters, signal?: AbortSignal) {
  const { data } = await apiClient.get<Page<Doctor>>('/doctors/', {
    signal,
    params: withoutBlanks(filters),
  })
  return data
}

export async function fetchDoctor(id: string, signal?: AbortSignal) {
  const { data } = await apiClient.get<Doctor>(`/doctors/${id}/`, { signal })
  return data
}

export async function fetchFreeSlots(
  doctorId: string,
  dates: { date_from: string; date_to: string },
  signal?: AbortSignal,
) {
  const { data } = await apiClient.get<FreeSlot[]>(`/doctors/${doctorId}/availability/`, {
    signal,
    params: dates,
  })
  return data
}

/** The API rejects blank filter values, so leave them out. */
export function withoutBlanks(params: object) {
  return Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== '' && value !== undefined),
  )
}
