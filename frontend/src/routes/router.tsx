import type { ComponentType } from 'react'
import { createBrowserRouter, Outlet } from 'react-router'
import Spinner from '../components/common/Spinner'
import PublicLayout from '../components/layout/PublicLayout'
import CrashPage from '../pages/public/CrashPage'
import LandingPage from '../pages/public/LandingPage'
import LoginPage from '../pages/public/LoginPage'
import NotFoundPage from '../pages/public/NotFoundPage'
import UnauthorizedPage from '../pages/public/UnauthorizedPage'
import RequireRole from './RequireRole'

/** Download a page's code only when someone opens it. */
const page = (load: () => Promise<{ default: ComponentType }>) => ({
  lazy: async () => ({ Component: (await load()).default }),
})

const account = page(() => import('../pages/account/AccountPage'))
const notifications = page(() => import('../features/notifications/NotificationsPage'))
const appointmentDetail = page(
  () => import('../features/appointments/AppointmentDetailPage'),
)
const staffAppointments = page(() => import('../features/appointments/StaffAppointments'))
const queueBoard = page(() => import('../features/queue/QueueBoard'))
const records = page(() => import('../features/records/RecordsPage'))
const recordDetail = page(() => import('../features/records/RecordDetailPage'))

export const router = createBrowserRouter([
  {
    Component: Outlet,
    ErrorBoundary: CrashPage,
    HydrateFallback: Spinner,
    children: [
      {
        Component: PublicLayout,
        children: [
          { index: true, Component: LandingPage },
          { path: 'login', Component: LoginPage },
          { path: 'register', ...page(() => import('../pages/public/RegisterPage')) },
          { path: 'unauthorized', Component: UnauthorizedPage },
          { path: '*', Component: NotFoundPage },
        ],
      },
      {
        path: 'patient',
        element: <RequireRole role="PATIENT" />,
        children: [
          { index: true, ...page(() => import('../pages/patient/PatientDashboard')) },
          { path: 'doctors', ...page(() => import('../pages/patient/FindDoctorPage')) },
          { path: 'doctors/:id/book', ...page(() => import('../pages/patient/BookingPage')) },
          {
            path: 'appointments',
            ...page(() => import('../pages/patient/PatientAppointmentsPage')),
          },
          { path: 'appointments/:id', ...appointmentDetail },
          { path: 'queue', ...page(() => import('../pages/patient/PatientQueuePage')) },
          { path: 'records', ...records },
          { path: 'records/:id', ...recordDetail },
          { path: 'notifications', ...notifications },
          { path: 'account', ...account },
          { path: '*', Component: NotFoundPage },
        ],
      },
      {
        path: 'doctor',
        element: <RequireRole role="DOCTOR" />,
        children: [
          { index: true, ...page(() => import('../pages/doctor/DoctorDashboard')) },
          { path: 'schedule', ...page(() => import('../pages/doctor/SchedulePage')) },
          {
            path: 'appointments',
            ...page(() => import('../pages/doctor/DoctorAppointmentsPage')),
          },
          { path: 'appointments/:id', ...appointmentDetail },
          { path: 'queue', ...queueBoard },
          {
            path: 'consultations/:id',
            ...page(() => import('../pages/doctor/ConsultationPage')),
          },
          { path: 'records', ...records },
          { path: 'records/:id', ...recordDetail },
          {
            path: 'analytics',
            ...page(() => import('../pages/doctor/DoctorAnalyticsPage')),
          },
          { path: 'notifications', ...notifications },
          { path: 'account', ...account },
          { path: '*', Component: NotFoundPage },
        ],
      },
      {
        path: 'receptionist',
        element: <RequireRole role="RECEPTIONIST" />,
        children: [
          {
            index: true,
            ...page(() => import('../pages/receptionist/ReceptionistDashboard')),
          },
          { path: 'appointments', ...staffAppointments },
          { path: 'queue', ...queueBoard },
          { path: 'notifications', ...notifications },
          { path: 'account', ...account },
          { path: '*', Component: NotFoundPage },
        ],
      },
      {
        path: 'manage',
        element: <RequireRole role="ADMIN" />,
        children: [
          { index: true, ...page(() => import('../pages/admin/AdminDashboard')) },
          { path: 'appointments', ...staffAppointments },
          { path: 'queue', ...queueBoard },
          { path: 'clinics', ...page(() => import('../pages/admin/ClinicDirectoryPage')) },
          { path: 'analytics', ...page(() => import('../pages/admin/AdminAnalyticsPage')) },
          { path: 'notifications', ...notifications },
          { path: 'account', ...account },
          { path: '*', Component: NotFoundPage },
        ],
      },
    ],
  },
])
