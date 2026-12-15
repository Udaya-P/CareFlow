import type {
  MedicalRecord,
  MedicalRecordInput,
  Page,
  PrescriptionInput,
} from '../types/api'
import apiClient from './apiClient'
import { withoutBlanks } from './clinicService'

export interface RecordFilters {
  date_from?: string
  date_to?: string
  appointment?: string
  patient?: string
  page?: number
  page_size?: number
}

export async function fetchRecords(filters: RecordFilters, signal?: AbortSignal) {
  const { data } = await apiClient.get<Page<MedicalRecord>>('/medical-records/', {
    signal,
    params: withoutBlanks(filters),
  })
  return data
}

export async function fetchRecord(id: string, signal?: AbortSignal) {
  const { data } = await apiClient.get<MedicalRecord>(`/medical-records/${id}/`, { signal })
  return data
}

export async function createRecord(appointmentId: string, input: MedicalRecordInput) {
  await apiClient.post('/medical-records/', { appointment_id: appointmentId, ...input })
}

export async function updateRecord(id: string, input: MedicalRecordInput) {
  await apiClient.patch(`/medical-records/${id}/`, input)
}

export async function addPrescription(recordId: string, input: PrescriptionInput) {
  await apiClient.post(`/medical-records/${recordId}/prescriptions/`, input)
}

export async function updatePrescription(id: string, input: PrescriptionInput) {
  await apiClient.patch(`/prescriptions/${id}/`, input)
}

export async function deletePrescription(id: string) {
  await apiClient.delete(`/prescriptions/${id}/`)
}
