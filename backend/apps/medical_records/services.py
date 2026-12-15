"""Changes to medical records and prescriptions.

Every change locks the appointment first and requires a consultation in
progress. Completing a consultation takes the same lock, so nothing can change
once it is completed. Records and prescriptions need no lock of their own.
"""

from datetime import timedelta

from django.http import Http404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.authorization import medical_records_for, prescriptions_for
from apps.api import Conflict, atomic_or_conflict
from apps.appointments.models import Appointment
from apps.appointments.services import lock_appointment
from apps.medical_records.models import MedicalRecord, Prescription

MAX_FOLLOW_UP_DAYS = 730
RECORD_EXISTS_MESSAGE = "This appointment already has a medical record."
RECORD_CONSTRAINTS = {
    "medical_records_medicalrecord_appointment_id_key": RECORD_EXISTS_MESSAGE
}


def create_record(user, appointment_id, fields):
    with atomic_or_conflict(RECORD_CONSTRAINTS):
        appointment = _lock_consultation(user, appointment_id)
        if MedicalRecord.objects.filter(appointment=appointment).exists():
            raise Conflict(RECORD_EXISTS_MESSAGE)
        _check_follow_up(appointment, fields)
        return MedicalRecord.objects.create(appointment=appointment, **fields)


def update_record(user, record_id, fields):
    with atomic_or_conflict({}):
        appointment, record = _lock_record(user, record_id)
        _check_follow_up(appointment, fields)
        return _update(record, fields)


def add_prescription(user, record_id, fields):
    with atomic_or_conflict({}):
        _, record = _lock_record(user, record_id)
        return Prescription.objects.create(medical_record=record, **fields)


def update_prescription(user, prescription_id, fields):
    with atomic_or_conflict({}):
        return _update(_lock_prescription(user, prescription_id), fields)


def delete_prescription(user, prescription_id):
    """Remove a prescription added by mistake, before the patient can see it."""
    with atomic_or_conflict({}):
        _lock_prescription(user, prescription_id).delete()


def _lock_consultation(user, appointment_id):
    appointment = lock_appointment(user, appointment_id)
    if appointment.status != Appointment.Status.IN_PROGRESS:
        raise Conflict("This is only possible while the consultation is in progress.")
    return appointment


def _lock_record(user, record_id):
    records = medical_records_for(user).filter(pk=record_id)
    appointment_id = records.values_list("appointment_id", flat=True).first()
    if appointment_id is None:
        raise Http404
    appointment = _lock_consultation(user, appointment_id)
    return appointment, MedicalRecord.objects.get(pk=record_id)


def _lock_prescription(user, prescription_id):
    prescriptions = prescriptions_for(user).filter(pk=prescription_id)
    record_id = prescriptions.values_list("medical_record_id", flat=True).first()
    if record_id is None:
        raise Http404
    _lock_record(user, record_id)
    # It may have been deleted while waiting for the lock.
    prescription = Prescription.objects.filter(pk=prescription_id).first()
    if prescription is None:
        raise Http404
    return prescription


def _check_follow_up(appointment, fields):
    follow_up = fields.get("follow_up_date")
    if follow_up is None:
        return
    visit = timezone.localdate(appointment.availability_slot.start_time)
    if not visit < follow_up <= visit + timedelta(days=MAX_FOLLOW_UP_DAYS):
        raise ValidationError(
            {
                "follow_up_date": [
                    "Choose a date after the appointment, within two years."
                ]
            }
        )


def _update(instance, fields):
    for name, value in fields.items():
        setattr(instance, name, value)
    instance.save(update_fields=[*fields, "updated_at"])
    return instance
