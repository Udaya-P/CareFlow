"""Doctor eligibility and availability slot rules.

Every write in CareFlow's scheduling takes row locks in this order, skipping
those it does not need: patient, appointment, doctor, slots by ID.
See docs/appointment-booking.md.
"""

from datetime import datetime, timedelta

from django.db.models import Exists, OuterRef
from django.http import Http404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.authorization import managed_slots_for
from apps.accounts.models import User
from apps.accounts.services import reload_actor
from apps.api import Conflict, atomic_or_conflict
from apps.appointments.models import Appointment
from apps.doctors.models import AvailabilitySlot, Doctor

MIN_SLOT_MINUTES = 10
MAX_SLOT_MINUTES = 120
MAX_DAYS_AHEAD = 365
MAX_BULK_DAYS = 31
MAX_BULK_SLOTS = 500
MAX_REPORTED_CONFLICTS = 20

TOO_FAR_AHEAD_MESSAGE = f"Slots can be at most {MAX_DAYS_AHEAD} days ahead."
SLOT_CONSTRAINTS = {
    "slot_no_overlap_per_doctor": "This slot overlaps another active slot.",
    "slot_unique_per_doctor": "An identical slot already exists.",
}


def active_doctors():
    """Doctors whose account, department and clinic are all active."""
    return Doctor.objects.filter(
        user__is_active=True,
        user__role=User.Role.DOCTOR,
        department__is_active=True,
        department__clinic__is_active=True,
    )


def is_occupied(slot_reference="pk"):
    """Whether a slot has an appointment that prevents another booking."""
    return Exists(
        Appointment.objects.filter(availability_slot=OuterRef(slot_reference)).exclude(
            status__in=Appointment.SLOT_RELEASING_STATUSES
        )
    )


def bookable_slots():
    """Active slots of doctors who accept bookings. Some may be taken or past."""
    return AvailabilitySlot.objects.filter(
        is_active=True, doctor__in=active_doctors().filter(is_available=True)
    )


def available_slots():
    return bookable_slots().filter(~is_occupied(), start_time__gt=timezone.now())


def build_slot_times(start_date, end_date, sessions, slot_duration_minutes, weekdays):
    duration = timedelta(minutes=slot_duration_minutes)
    times = []
    for offset in range((end_date - start_date).days + 1):
        date = start_date + timedelta(days=offset)
        if date.weekday() not in weekdays:
            continue
        for session in sessions:
            start = timezone.make_aware(datetime.combine(date, session["start_time"]))
            session_end = timezone.make_aware(
                datetime.combine(date, session["end_time"])
            )
            if (session_end - start) % duration:
                raise ValidationError(
                    {"sessions": ["Each session must divide evenly into slots."]}
                )
            while start < session_end:
                times.append((start, start + duration))
                start += duration
            if len(times) > MAX_BULK_SLOTS:
                raise ValidationError(
                    {"detail": f"Create at most {MAX_BULK_SLOTS} slots at once."}
                )
    if not times:
        raise ValidationError({"weekdays": ["No dates in the range match."]})
    return times


def create_slots(user, times):
    """Create every slot or none. `times` is a list of (start, end) pairs."""
    with atomic_or_conflict(SLOT_CONSTRAINTS):
        doctor = _lock_doctor(user)
        _check_doctor_is_active(doctor)
        for start, end in times:
            _check_times(start, end)
        _check_no_conflicts(doctor, times)
        return AvailabilitySlot.objects.bulk_create(
            AvailabilitySlot(doctor=doctor, start_time=start, end_time=end)
            for start, end in times
        )


def update_slot(user, slot_id, *, start_time=None, end_time=None):
    with atomic_or_conflict(SLOT_CONSTRAINTS):
        doctor = _lock_doctor(user)
        slot = _lock_future_slot(user, slot_id)
        _check_doctor_is_active(doctor)
        if not slot.is_active:
            raise Conflict("Reactivate the slot before changing it.")
        # Appointments take their time from the slot, even cancelled ones.
        if slot.appointments.exists():
            raise Conflict("A slot with appointment history cannot be changed.")
        slot.start_time = start_time or slot.start_time
        slot.end_time = end_time or slot.end_time
        _check_times(slot.start_time, slot.end_time)
        _check_no_conflicts(
            doctor, [(slot.start_time, slot.end_time)], exclude_id=slot.pk
        )
        slot.save(update_fields=["start_time", "end_time", "updated_at"])
        return slot


def set_slot_active(user, slot_id, is_active):
    """Activate or deactivate a slot. Repeating the request changes nothing."""
    with atomic_or_conflict(SLOT_CONSTRAINTS):
        doctor = _lock_doctor(user)
        slot = _lock_future_slot(user, slot_id)
        if slot.is_active == is_active:
            return slot
        if is_active:
            _check_doctor_is_active(doctor)
            _check_no_conflicts(
                doctor, [(slot.start_time, slot.end_time)], exclude_id=slot.pk
            )
        elif slot.is_booked:
            raise Conflict("A booked slot cannot be deactivated.")
        slot.is_active = is_active
        slot.save(update_fields=["is_active", "updated_at"])
        return slot


def _lock_doctor(user):
    """Lock the doctor, so changes to one schedule happen one at a time."""
    doctor = Doctor.objects.select_for_update(no_key=True).filter(user=user).first()
    user = reload_actor(user)
    if doctor is None or user.role != User.Role.DOCTOR:
        raise PermissionDenied("This account has no doctor profile.")
    return doctor


def _check_doctor_is_active(doctor):
    if not active_doctors().filter(pk=doctor.pk).exists():
        raise PermissionDenied("Your clinic or department is not active.")


def _lock_future_slot(user, slot_id):
    slots = managed_slots_for(user).filter(pk=slot_id)
    if slots.select_for_update(no_key=True, of=("self",)).first() is None:
        raise Http404
    # Read the booking state only now. Bookings also lock the slot, so it
    # cannot change again before this transaction ends.
    slot = slots.annotate(is_booked=is_occupied()).get()
    if slot.start_time <= timezone.now():
        raise Conflict("This slot has already started.")
    return slot


def _check_times(start, end):
    now = timezone.now()
    if start <= now:
        raise ValidationError({"start_time": ["The slot must start in the future."]})
    if start > now + timedelta(days=MAX_DAYS_AHEAD + 1):
        raise ValidationError({"start_time": [TOO_FAR_AHEAD_MESSAGE]})
    if end <= start:
        raise ValidationError({"end_time": ["End time must be after start time."]})
    minutes = (end - start).total_seconds() / 60
    if not MIN_SLOT_MINUTES <= minutes <= MAX_SLOT_MINUTES:
        raise ValidationError(
            {
                "end_time": [
                    f"A slot must last {MIN_SLOT_MINUTES} to {MAX_SLOT_MINUTES} minutes."
                ]
            }
        )


def _check_no_conflicts(doctor, times, exclude_id=None):
    """Explain conflicts clearly. The constraints remain the final protection."""
    nearby = doctor.availability_slots.filter(
        start_time__lt=max(end for _, end in times),
        end_time__gt=min(start for start, _ in times),
    ).exclude(pk=exclude_id)
    requested = set(times)
    conflicts = []
    for slot in nearby:
        if (slot.start_time, slot.end_time) in requested and not slot.is_active:
            problem = "An identical inactive slot exists. Reactivate it instead."
        elif slot.is_active and any(
            slot.start_time < end and slot.end_time > start for start, end in times
        ):
            problem = "Overlaps this active slot."
        else:
            continue
        conflicts.append(
            {
                "slot_id": str(slot.pk),
                "start_time": timezone.localtime(slot.start_time).isoformat(),
                "end_time": timezone.localtime(slot.end_time).isoformat(),
                "problem": problem,
            }
        )
    if conflicts:
        raise Conflict(
            {
                "detail": f"{len(conflicts)} existing slots conflict. Nothing was changed.",
                "conflicts": conflicts[:MAX_REPORTED_CONFLICTS],
            }
        )
