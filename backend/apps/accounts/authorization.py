"""Which records each user can reach.

Each function returns a queryset filtered in PostgreSQL. Anything not granted
here, including to inactive users and unknown roles, is an empty queryset.

Reaching a record does not authorize an operation on it. Views must also use
the permission classes in permissions.py. See docs/access-control.md.
"""

from apps.accounts.models import User
from apps.ai_assistant.models import AISummary
from apps.appointments.models import Appointment, QueueEntry
from apps.doctors.models import AvailabilitySlot, Doctor
from apps.medical_records.models import MedicalRecord, Prescription
from apps.notifications.models import Notification

Role = User.Role


def active_role(user):
    """Return the user's role, or None if they are anonymous or inactive."""
    if user and user.is_authenticated and user.is_active:
        return user.role
    return None


def appointments_for(user):
    appointments = Appointment.objects.all()
    role = active_role(user)
    if role == Role.PATIENT:
        return appointments.filter(patient__user=user)
    if role == Role.DOCTOR:
        return appointments.filter(availability_slot__doctor__user=user)
    if role == Role.RECEPTIONIST and user.clinic_id:
        return appointments.filter(
            availability_slot__doctor__department__clinic=user.clinic_id
        )
    if role == Role.ADMIN:
        return appointments
    return appointments.none()


def queue_entries_for(user):
    entries = QueueEntry.objects.all()
    role = active_role(user)
    if role == Role.PATIENT:
        return entries.filter(appointment__patient__user=user)
    if role == Role.DOCTOR:
        return entries.filter(doctor__user=user)
    if role == Role.RECEPTIONIST and user.clinic_id:
        return entries.filter(doctor__department__clinic=user.clinic_id)
    if role == Role.ADMIN:
        return entries
    return entries.none()


def queue_doctors_for(user):
    """Doctors whose queue the user can manage."""
    doctors = Doctor.objects.all()
    role = active_role(user)
    if role == Role.DOCTOR:
        return doctors.filter(user=user)
    if role == Role.RECEPTIONIST and user.clinic_id:
        return doctors.filter(department__clinic=user.clinic_id)
    if role == Role.ADMIN:
        return doctors
    return doctors.none()


def medical_records_for(user):
    """Limit rows only. Patient-facing serializers must also limit the fields.

    Patients reach a record once the consultation is completed, not before.
    """
    records = MedicalRecord.objects.all()
    role = active_role(user)
    if role == Role.PATIENT:
        return records.filter(
            appointment__patient__user=user,
            appointment__status=Appointment.Status.COMPLETED,
        )
    if role == Role.DOCTOR:
        return records.filter(appointment__availability_slot__doctor__user=user)
    return records.none()


def prescriptions_for(user):
    return Prescription.objects.filter(medical_record__in=medical_records_for(user))


def ai_summaries_for(user):
    if active_role(user) == Role.DOCTOR:
        return AISummary.objects.filter(medical_record__in=medical_records_for(user))
    return AISummary.objects.none()


def notifications_for(user):
    if active_role(user) in Role.values:
        return Notification.objects.filter(user=user)
    return Notification.objects.none()


def managed_slots_for(user):
    """Slots a doctor can manage. Browsing available slots is a separate query."""
    if active_role(user) == Role.DOCTOR:
        return AvailabilitySlot.objects.filter(doctor__user=user)
    return AvailabilitySlot.objects.none()


SCOPES = {
    Appointment: appointments_for,
    QueueEntry: queue_entries_for,
    MedicalRecord: medical_records_for,
    Prescription: prescriptions_for,
    AISummary: ai_summaries_for,
    Notification: notifications_for,
    AvailabilitySlot: managed_slots_for,
}
