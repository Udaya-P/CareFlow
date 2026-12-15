import {
  Building2,
  CalendarClock,
  CalendarDays,
  ChartColumn,
  ClipboardList,
  FileText,
  LayoutDashboard,
  ListOrdered,
  Stethoscope,
  type LucideIcon,
} from 'lucide-react'
import type { Role } from '../../types/api'

export interface NavItem {
  label: string
  to: string
  icon: LucideIcon
}

export const navigation: Record<Role, NavItem[]> = {
  PATIENT: [
    { label: 'Dashboard', to: '/patient', icon: LayoutDashboard },
    { label: 'Find a doctor', to: '/patient/doctors', icon: Stethoscope },
    { label: 'Appointments', to: '/patient/appointments', icon: CalendarDays },
    { label: 'My queue', to: '/patient/queue', icon: ListOrdered },
    { label: 'Medical records', to: '/patient/records', icon: FileText },
  ],
  DOCTOR: [
    { label: 'Dashboard', to: '/doctor', icon: LayoutDashboard },
    { label: 'Queue', to: '/doctor/queue', icon: ListOrdered },
    { label: 'Appointments', to: '/doctor/appointments', icon: CalendarDays },
    { label: 'My schedule', to: '/doctor/schedule', icon: CalendarClock },
    { label: 'Medical records', to: '/doctor/records', icon: FileText },
    { label: 'Analytics', to: '/doctor/analytics', icon: ChartColumn },
  ],
  RECEPTIONIST: [
    { label: 'Dashboard', to: '/receptionist', icon: LayoutDashboard },
    { label: 'Appointments', to: '/receptionist/appointments', icon: ClipboardList },
    { label: 'Queue', to: '/receptionist/queue', icon: ListOrdered },
  ],
  ADMIN: [
    { label: 'Dashboard', to: '/manage', icon: LayoutDashboard },
    { label: 'Appointments', to: '/manage/appointments', icon: ClipboardList },
    { label: 'Queues', to: '/manage/queue', icon: ListOrdered },
    { label: 'Clinics', to: '/manage/clinics', icon: Building2 },
    { label: 'Analytics', to: '/manage/analytics', icon: ChartColumn },
  ],
}

export const roleLabels: Record<Role, string> = {
  PATIENT: 'Patient',
  DOCTOR: 'Doctor',
  RECEPTIONIST: 'Receptionist',
  ADMIN: 'Administrator',
}
