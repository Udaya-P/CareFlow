import { fetchClinics, fetchDepartments, fetchDoctors } from '../services/clinicService'
import { useApi } from './useApi'

// The largest page the API allows. The whole chain has 24 doctors.
const ALL = 100

export const useClinics = (isEnabled = true) =>
  useApi(isEnabled ? 'clinics' : null, (signal) => fetchClinics(signal))

export const useDepartments = (clinicId: string) =>
  useApi(clinicId ? `departments:${clinicId}` : null, (signal) =>
    fetchDepartments(clinicId, signal),
  )

export const useDoctorOptions = (clinic: string, department = '') =>
  useApi(`doctors:${clinic}:${department}`, async (signal) =>
    (await fetchDoctors({ clinic, department, page_size: ALL }, signal)).results,
  )
