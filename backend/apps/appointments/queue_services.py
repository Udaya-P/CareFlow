"""Check-in, the daily queue and the consultation lifecycle.

Two row locks protect every change here:

- The doctor lock protects that doctor's tokens and queue entries.
- The appointment lock protects the appointment's status.

An operation that changes both takes the appointment first, then the doctor.
Calling, skipping and rejoining change only the queue entry, so they take the
doctor lock alone. See docs/patient-care.md.
"""

from datetime import timedelta

from django.db.models import Case, Count, Max, OuterRef, Q, Subquery, When
from django.db.models.functions import Coalesce
from django.http import Http404
from django.utils import timezone

from apps.accounts.authorization import queue_doctors_for, queue_entries_for
from apps.accounts.services import reload_actor
from apps.api import Conflict, atomic_or_conflict
from apps.appointments.models import Appointment, QueueEntry
from apps.appointments.services import check_transition, lock_appointment, lock_slots
from apps.doctors.models import Doctor
from apps.medical_records.models import MedicalRecord
from apps.notifications.facade import notifications
from apps.realtime.events import EventType

Status = Appointment.Status
QueueStatus = QueueEntry.Status

QUEUE_TRANSITIONS = {
    QueueStatus.WAITING: {QueueStatus.CALLED, QueueStatus.SKIPPED},
    QueueStatus.CALLED: {QueueStatus.IN_CONSULTATION, QueueStatus.SKIPPED},
    QueueStatus.SKIPPED: {QueueStatus.WAITING},
    QueueStatus.IN_CONSULTATION: {QueueStatus.COMPLETED},
}
# A doctor can have one of these at a time on each day.
WITH_DOCTOR = (QueueStatus.CALLED, QueueStatus.IN_CONSULTATION)
NO_SHOW_GRACE = timedelta(minutes=15)
QUEUE_CONSTRAINTS = {
    "appointments_queueentry_appointment_id_key": "This patient is already checked in.",
    "queue_unique_token_per_doctor_day": "Another patient took this token. Try again.",
}


def queue_details(user):
    """The user's queue entries with everything the serializers need."""
    ahead = (
        QueueEntry.objects.filter(
            doctor=OuterRef("doctor"), queue_date=OuterRef("queue_date")
        )
        .filter(
            Q(status=QueueStatus.WAITING, token_number__lt=OuterRef("token_number"))
            | Q(status__in=WITH_DOCTOR)
        )
        .order_by()
        .values("doctor")
        .annotate(count=Count("pk"))
        .values("count")
    )
    return (
        queue_entries_for(user)
        .select_related(
            "doctor__user",
            "doctor__department__clinic",
            "appointment__patient__user",
            "appointment__availability_slot",
        )
        .annotate(
            patients_ahead=Case(
                When(status=QueueStatus.WAITING, then=Coalesce(Subquery(ahead), 0)),
                default=None,
            )
        )
        .order_by("queue_date", "doctor", "token_number")
    )


def check_in(user, appointment_id):
    with atomic_or_conflict(QUEUE_CONSTRAINTS):
        appointment = lock_appointment(user, appointment_id)
        check_transition(appointment, Status.CHECKED_IN)
        slot = appointment.availability_slot
        queue_date = timezone.localdate(slot.start_time)
        if queue_date != timezone.localdate():
            raise Conflict("Patients can check in only on the day of the visit.")

        # The doctor's row exists even when the day has no entries to lock.
        _lock_doctor(slot.doctor_id)
        # Entries are never deleted, so the highest token was the last issued.
        last_token = QueueEntry.objects.filter(
            doctor=slot.doctor_id, queue_date=queue_date
        ).aggregate(last=Max("token_number"))["last"]
        _set_appointment_status(appointment, Status.CHECKED_IN)
        entry = QueueEntry.objects.create(
            appointment=appointment,
            doctor_id=slot.doctor_id,
            queue_date=queue_date,
            token_number=(last_token or 0) + 1,
            checked_in_at=timezone.now(),
        )
        notifications.announce(EventType.PATIENT_CHECKED_IN, appointment, entry)
        return entry


def mark_no_show(user, appointment_id):
    with atomic_or_conflict({}):
        appointment = lock_appointment(user, appointment_id)
        check_transition(appointment, Status.NO_SHOW)
        slot = appointment.availability_slot
        if timezone.now() < slot.start_time + NO_SHOW_GRACE:
            raise Conflict(
                "A patient can be marked as a no-show from 15 minutes after the "
                "start time."
            )
        _lock_doctor(slot.doctor_id)
        # A no-show releases the slot, so it takes the same lock as cancelling.
        lock_slots(slot.pk)
        entry = QueueEntry.objects.filter(appointment=appointment).first()
        if entry and entry.status != QueueStatus.SKIPPED:
            _set_queue_status(entry, QueueStatus.SKIPPED)
        _set_appointment_status(appointment, Status.NO_SHOW)
        notifications.announce(EventType.PATIENT_NO_SHOW, appointment, entry)
        return appointment


def call(user, entry_id):
    with atomic_or_conflict({}):
        entry = _lock_queue_entry(user, entry_id)
        _check_queue_transition(entry, QueueStatus.CALLED)
        _check_doctor_is_free(entry.doctor_id, entry.queue_date)
        return _move_in_queue(entry, QueueStatus.CALLED, EventType.QUEUE_CALLED)


def call_next(user, doctor_id=None):
    """Call the lowest waiting token. Doctors always use their own queue."""
    with atomic_or_conflict({}):
        doctors = queue_doctors_for(user)
        if doctor_id:
            doctors = doctors.filter(pk=doctor_id)
        doctor = doctors.first()
        if doctor is None:
            raise Http404
        _lock_doctor(doctor.pk)
        if not queue_doctors_for(reload_actor(user)).filter(pk=doctor.pk).exists():
            raise Http404

        today = timezone.localdate()
        _check_doctor_is_free(doctor.pk, today)
        entry = (
            QueueEntry.objects.filter(
                doctor=doctor,
                queue_date=today,
                status=QueueStatus.WAITING,
                appointment__status=Status.CHECKED_IN,
            )
            .order_by("token_number")
            .first()
        )
        if entry is None:
            raise Conflict("No patients are waiting.")
        return _move_in_queue(entry, QueueStatus.CALLED, EventType.QUEUE_CALLED)


def skip(user, entry_id):
    with atomic_or_conflict({}):
        entry = _lock_queue_entry(user, entry_id)
        _check_queue_transition(entry, QueueStatus.SKIPPED)
        return _move_in_queue(entry, QueueStatus.SKIPPED, EventType.QUEUE_SKIPPED)


def rejoin(user, entry_id):
    """Return a skipped patient to the queue, with their original token."""
    with atomic_or_conflict({}):
        entry = _lock_queue_entry(user, entry_id)
        _check_queue_transition(entry, QueueStatus.WAITING)
        return _move_in_queue(entry, QueueStatus.WAITING, EventType.QUEUE_REJOINED)


def start_consultation(user, entry_id):
    with atomic_or_conflict({}):
        appointment, entry = _lock_visit(user, entry_id)
        _check_queue_transition(entry, QueueStatus.IN_CONSULTATION)
        check_transition(appointment, Status.IN_PROGRESS)
        _check_is_today(entry)
        _check_doctor_is_free(entry.doctor_id, entry.queue_date, exclude=entry)
        # Servers' clocks can differ slightly, and the start cannot come first.
        entry.consultation_started_at = max(timezone.now(), entry.checked_in_at)
        _set_queue_status(
            entry, QueueStatus.IN_CONSULTATION, "consultation_started_at"
        )
        _set_appointment_status(appointment, Status.IN_PROGRESS)
        notifications.announce(EventType.CONSULTATION_STARTED, appointment, entry)
        return entry


def complete_consultation(user, entry_id):
    """Finish a consultation. Allowed later than the day of the visit."""
    with atomic_or_conflict({}):
        appointment, entry = _lock_visit(user, entry_id)
        _check_queue_transition(entry, QueueStatus.COMPLETED)
        check_transition(appointment, Status.COMPLETED)
        if not MedicalRecord.objects.filter(appointment=appointment).exists():
            raise Conflict("Add a medical record before completing the consultation.")
        entry.consultation_completed_at = max(
            timezone.now(), entry.consultation_started_at
        )
        _set_queue_status(entry, QueueStatus.COMPLETED, "consultation_completed_at")
        _set_appointment_status(appointment, Status.COMPLETED)
        notifications.announce(EventType.CONSULTATION_COMPLETED, appointment, entry)
        return entry


def _lock_doctor(doctor_id):
    Doctor.objects.select_for_update(no_key=True).get(pk=doctor_id)


def _lock_queue_entry(user, entry_id):
    """Lock an entry's doctor and return the entry, for changes to it alone.

    Checking the appointment's status is safe without its lock: everything that
    moves an appointment out of CHECKED_IN also takes the doctor lock.
    """
    entries = queue_entries_for(user).filter(pk=entry_id)
    doctor_id = entries.values_list("doctor_id", flat=True).first()
    if doctor_id is None:
        raise Http404
    _lock_doctor(doctor_id)
    entry = (
        queue_entries_for(reload_actor(user))
        .select_related("appointment")
        .filter(pk=entry_id)
        .first()
    )
    if entry is None:
        raise Http404
    _check_is_today(entry)
    if entry.appointment.status != Status.CHECKED_IN:
        raise Conflict("This patient is not checked in.")
    return entry


def _lock_visit(user, entry_id):
    """Lock an entry's appointment, then its doctor, for changes to both."""
    entries = queue_entries_for(user).filter(pk=entry_id)
    appointment_id = entries.values_list("appointment_id", flat=True).first()
    if appointment_id is None:
        raise Http404
    appointment = lock_appointment(user, appointment_id)
    _lock_doctor(appointment.availability_slot.doctor_id)
    return appointment, QueueEntry.objects.get(pk=entry_id)


def _check_queue_transition(entry, new_status):
    if new_status not in QUEUE_TRANSITIONS.get(entry.status, ()):
        raise Conflict(
            f"A queue entry that is {entry.get_status_display().lower()} "
            f"cannot become {QueueStatus(new_status).label.lower()}."
        )


def _check_is_today(entry):
    if entry.queue_date != timezone.localdate():
        raise Conflict("This queue entry is not for today.")


def _check_doctor_is_free(doctor_id, queue_date, exclude=None):
    busy = QueueEntry.objects.filter(
        doctor=doctor_id, queue_date=queue_date, status__in=WITH_DOCTOR
    )
    if exclude:
        busy = busy.exclude(pk=exclude.pk)
    if busy.exists():
        raise Conflict("The doctor already has a patient called or in consultation.")


def _move_in_queue(entry, status, event_type):
    _set_queue_status(entry, status)
    notifications.announce(event_type, entry.appointment, entry)
    return entry


def _set_queue_status(entry, status, *changed_fields):
    entry.status = status
    entry.save(update_fields=["status", "updated_at", *changed_fields])
    return entry


def _set_appointment_status(appointment, status):
    appointment.status = status
    appointment.save(update_fields=["status", "updated_at"])
