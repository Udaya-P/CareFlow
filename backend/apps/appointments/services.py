"""Booking, confirmation, cancellation and rescheduling.

Row locks are always taken in the same order: patient, appointment, doctor,
slots by ID. Check-in and the queue are in queue_services.py. Everything checked before a lock is checked again after it.
See docs/appointment-booking.md.
"""

from django.http import Http404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.authorization import appointments_for
from apps.accounts.models import Patient, User
from apps.accounts.services import reload_actor
from apps.api import Conflict, atomic_or_conflict
from apps.appointments.models import Appointment
from apps.doctors.models import AvailabilitySlot
from apps.doctors.services import bookable_slots
from apps.notifications.facade import notifications
from apps.realtime.events import EventType

Status = Appointment.Status

ALLOWED_TRANSITIONS = {
    Status.BOOKED: {
        Status.CONFIRMED,
        Status.CANCELLED,
        Status.CHECKED_IN,
        Status.NO_SHOW,
    },
    Status.CONFIRMED: {Status.CANCELLED, Status.CHECKED_IN, Status.NO_SHOW},
    Status.CHECKED_IN: {Status.IN_PROGRESS, Status.NO_SHOW},
    Status.IN_PROGRESS: {Status.COMPLETED},
}
# A patient cannot hold two of these at overlapping times.
ACTIVE_STATUSES = (
    Status.BOOKED,
    Status.CONFIRMED,
    Status.CHECKED_IN,
    Status.IN_PROGRESS,
)
SLOT_TAKEN_MESSAGE = "This slot is already booked."
BOOKING_CONSTRAINTS = {"appointment_one_booking_per_slot": SLOT_TAKEN_MESSAGE}
RESCHEDULED_REASON = "Rescheduled to a different time."


def book_appointment(user, slot_id, reason=""):
    with atomic_or_conflict(BOOKING_CONSTRAINTS):
        patient = _lock_patient(user=user)
        if reload_actor(user).role != User.Role.PATIENT:
            raise PermissionDenied("Only patients can book appointments.")
        slot = lock_slots(slot_id).get(slot_id)
        _check_slot_is_bookable(slot)
        appointment = _create_booking(patient, slot, reason)
        notifications.announce(EventType.APPOINTMENT_BOOKED, appointment)
        return appointment


def confirm_appointment(user, appointment_id):
    """Confirm a booking. Confirming it again changes nothing."""
    with atomic_or_conflict({}):
        appointment = lock_appointment(user, appointment_id)
        if appointment.status != Status.CONFIRMED:
            _check_change_before_visit(appointment, Status.CONFIRMED)
            appointment.status = Status.CONFIRMED
            appointment.save(update_fields=["status", "updated_at"])
            notifications.announce(EventType.APPOINTMENT_CONFIRMED, appointment)
        return appointment


def cancel_appointment(user, appointment_id, reason=""):
    with atomic_or_conflict({}):
        appointment = lock_appointment(user, appointment_id)
        # Cancelling releases the slot, so bookings and deactivations of this
        # slot wait for the result instead of acting on the old state.
        lock_slots(appointment.availability_slot_id)
        _cancel(appointment, reason)
        notifications.announce(EventType.APPOINTMENT_CANCELLED, appointment)
        return appointment


def reschedule_appointment(user, appointment_id, new_slot_id, reason=""):
    """Cancel an appointment and book another slot with the same doctor.

    Both changes are in one transaction. If the new slot cannot be booked,
    the original appointment is unchanged.
    """
    with atomic_or_conflict(BOOKING_CONSTRAINTS):
        # An appointment's patient never changes, so it is safe to read first.
        patient_id = (
            appointments_for(user)
            .filter(pk=appointment_id)
            .values_list("patient_id", flat=True)
            .first()
        )
        if patient_id is None:
            raise Http404
        patient = _lock_patient(pk=patient_id)
        original = lock_appointment(user, appointment_id)
        slots = lock_slots(original.availability_slot_id, new_slot_id)
        new_slot = slots.get(new_slot_id)

        _check_change_before_visit(original, Status.CANCELLED)
        if not User.objects.filter(patient_profile=patient, is_active=True).exists():
            raise Conflict("The patient's account is not active.")
        if new_slot_id == original.availability_slot_id:
            raise ValidationError({"new_slot_id": ["Choose a different slot."]})
        _check_slot_is_bookable(new_slot, field="new_slot_id")
        if new_slot.doctor_id != slots[original.availability_slot_id].doctor_id:
            raise ValidationError(
                {"new_slot_id": ["Choose a slot with the same doctor."]}
            )

        # Cancelling first also removes the original from the overlap check.
        _cancel(original, f"Rescheduled: {reason}" if reason else RESCHEDULED_REASON)
        replacement = _create_booking(patient, new_slot, original.reason_for_visit)
        # One message about the move, not a cancellation and a booking.
        notifications.announce(EventType.APPOINTMENT_RESCHEDULED, replacement)
        return original, replacement


def _lock_patient(**lookup):
    """Lock the patient, so their bookings happen one at a time.

    No constraint can stop one patient's overlapping bookings with different
    doctors, so this lock is what prevents them.
    """
    patient = Patient.objects.select_for_update(no_key=True).filter(**lookup).first()
    if patient is None:
        raise PermissionDenied("This account has no patient profile.")
    return patient


def lock_appointment(user, appointment_id):
    appointments = appointments_for(user).filter(pk=appointment_id)
    if appointments.select_for_update(no_key=True, of=("self",)).first() is None:
        raise Http404
    # The user's role or clinic may have changed while waiting.
    appointment = appointments_for(reload_actor(user)).filter(pk=appointment_id).first()
    if appointment is None:
        raise Http404
    return appointment


def lock_slots(*slot_ids):
    slots = (
        AvailabilitySlot.objects.select_for_update(no_key=True)
        .filter(pk__in=slot_ids)
        .order_by("pk")
    )
    return {slot.pk: slot for slot in slots}


def _check_slot_is_bookable(slot, field="slot_id"):
    if slot is None or not bookable_slots().filter(pk=slot.pk).exists():
        raise Http404
    if slot.start_time <= timezone.now():
        raise ValidationError({field: ["This slot has already started."]})
    if slot.appointments.exclude(
        status__in=Appointment.SLOT_RELEASING_STATUSES
    ).exists():
        raise Conflict(SLOT_TAKEN_MESSAGE)


def _create_booking(patient, slot, reason):
    overlapping = patient.appointments.filter(
        status__in=ACTIVE_STATUSES,
        availability_slot__start_time__lt=slot.end_time,
        availability_slot__end_time__gt=slot.start_time,
    )
    if overlapping.exists():
        raise Conflict("The patient already has an appointment at this time.")
    return Appointment.objects.create(
        patient=patient, availability_slot=slot, reason_for_visit=reason
    )


def check_transition(appointment, new_status):
    if new_status not in ALLOWED_TRANSITIONS.get(appointment.status, ()):
        raise Conflict(
            f"An appointment that is {appointment.get_status_display().lower()} "
            f"cannot become {Status(new_status).label.lower()}."
        )


def _check_change_before_visit(appointment, new_status):
    check_transition(appointment, new_status)
    if appointment.availability_slot.start_time <= timezone.now():
        raise Conflict("This appointment's start time has passed.")


def _cancel(appointment, reason):
    _check_change_before_visit(appointment, Status.CANCELLED)
    appointment.status = Status.CANCELLED
    appointment.cancelled_at = timezone.now()
    appointment.cancellation_reason = reason
    appointment.save(
        update_fields=["status", "cancelled_at", "cancellation_reason", "updated_at"]
    )
