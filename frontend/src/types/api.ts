// These types match the Django serializers. See the Swagger page at /api/docs/.

export type Role = 'PATIENT' | 'DOCTOR' | 'RECEPTIONIST' | 'ADMIN'

export type AppointmentStatus =
  | 'BOOKED'
  | 'CONFIRMED'
  | 'CHECKED_IN'
  | 'IN_PROGRESS'
  | 'COMPLETED'
  | 'CANCELLED'
  | 'NO_SHOW'

export type QueueStatus = 'WAITING' | 'CALLED' | 'IN_CONSULTATION' | 'COMPLETED' | 'SKIPPED'

export interface NamedRecord {
  id: string
  name: string
}

export interface Page<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface User {
  id: string
  username: string
  email: string
  first_name: string
  last_name: string
  role: Role
}

export interface CurrentUser extends User {
  phone_number: string
  profile: {
    patient_id?: string
    doctor_id?: string
    department?: NamedRecord
    clinic?: NamedRecord
  } | null
}

export interface RegistrationInput {
  username: string
  email: string
  first_name: string
  last_name: string
  phone_number: string
  password: string
  confirm_password: string
}

export interface Clinic extends NamedRecord {
  branch_code: string
  address: string
  city: string
  phone_number: string
  email: string
}

export interface Department extends NamedRecord {
  description: string
}

export interface Doctor extends NamedRecord {
  specialization: string
  qualification: string
  years_of_experience: number
  consultation_fee: string
  is_available: boolean
  department: NamedRecord
  clinic: NamedRecord
}

export interface FreeSlot {
  id: string
  start_time: string
  end_time: string
}

export interface ManagedSlot extends FreeSlot {
  is_active: boolean
  is_booked: boolean
}

export type Weekday = 'MON' | 'TUE' | 'WED' | 'THU' | 'FRI' | 'SAT' | 'SUN'

export interface BulkSlotInput {
  start_date: string
  end_date: string
  sessions: { start_time: string; end_time: string }[]
  slot_duration_minutes: number
  weekdays: Weekday[]
}

export interface DoctorSummary extends NamedRecord {
  specialization: string
}

export interface Appointment {
  id: string
  status: AppointmentStatus
  start_time: string
  end_time: string
  doctor: DoctorSummary
  department: NamedRecord
  clinic: NamedRecord
  consultation_fee: string
  booked_at: string
  cancelled_at: string | null
  // Sent to doctors, receptionists and admins. Doctors do not get the phone number.
  patient?: NamedRecord & { phone_number?: string }
  // Sent only to the patient and the assigned doctor.
  reason_for_visit?: string
  cancellation_reason?: string
}

export interface QueueEntry {
  id: string
  appointment_id: string
  token_number: number
  queue_date: string
  status: QueueStatus
  patients_ahead: number | null
  start_time: string
  doctor: DoctorSummary
  department: NamedRecord
  clinic: NamedRecord
  checked_in_at: string
  consultation_started_at: string | null
  consultation_completed_at: string | null
  // Not sent to patients.
  patient?: NamedRecord
}

export interface PrescriptionInput {
  medication_name: string
  dosage: string
  frequency: string
  duration: string
  instructions: string
}

export interface Prescription extends PrescriptionInput {
  id: string
  medical_record_id: string
  created_at: string
  updated_at: string
}

export interface MedicalRecordInput {
  symptoms: string
  clinical_notes: string
  diagnosis: string
  treatment_plan: string
  follow_up_date: string | null
}

export interface MedicalRecord {
  id: string
  appointment_id: string
  visit_time: string
  doctor: DoctorSummary
  clinic: NamedRecord
  symptoms: string
  diagnosis: string
  treatment_plan: string
  follow_up_date: string | null
  prescriptions: Prescription[]
  created_at: string
  updated_at: string
  // Sent only to the assigned doctor.
  patient?: NamedRecord
  clinical_notes?: string
}

export interface Notification {
  id: string
  notification_type:
    | 'APPOINTMENT_BOOKED'
    | 'APPOINTMENT_CONFIRMED'
    | 'APPOINTMENT_CANCELLED'
    | 'APPOINTMENT_REMINDER'
    | 'QUEUE_UPDATE'
    | 'GENERAL'
  title: string
  message: string
  appointment_id: string | null
  is_read: boolean
  read_at: string | null
  created_at: string
}
