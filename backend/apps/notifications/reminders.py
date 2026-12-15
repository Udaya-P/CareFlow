"""Finds appointments that need a reminder.

Safe to run late, twice or on several workers at once: each appointment is
locked and checked again, and a unique event key allows each reminder once.
"""

from django.db import transaction
from django.db.models import Exists, F, OuterRef
from django.utils import timezone

from apps.appointments.models import Appointment
from apps.notifications.content import REMINDERS, UPCOMING
from apps.notifications.facade import notifications
from apps.notifications.models import Notification


def due(kind):
    """Appointments that should have this reminder now and do not have it yet.

    The window reaches from the due time almost to the visit, so a reminder
    missed while the scheduler was stopped is still sent.
    """
    now = timezone.now()
    lead = REMINDERS[kind]
    # Close to the visit, only the next reminder is useful.
    ends = max((other for other in REMINDERS.values() if other < lead), default=None)
    already_sent = Notification.objects.filter(
        appointment=OuterRef("pk"), event_key__startswith=f"{kind}:"
    )
    return Appointment.objects.filter(
        ~Exists(already_sent),
        status__in=UPCOMING,
        patient__user__is_active=True,
        availability_slot__start_time__gt=now + ends if ends else now,
        availability_slot__start_time__lte=now + lead,
        # Booked later than this reminder was due, so it would add nothing.
        booked_at__lte=F("availability_slot__start_time") - lead,
    )


def create_due():
    """Create every reminder that is due. Returns how many were created."""
    created = 0
    for kind in REMINDERS:
        for appointment_id in list(due(kind).values_list("pk", flat=True)):
            created += create(kind, appointment_id)
    return created


def create(kind, appointment_id):
    with transaction.atomic():
        # Cancelling and rescheduling take this lock too. If one of them has
        # it, the next scan looks at the result.
        appointment = (
            Appointment.objects.select_for_update(no_key=True, skip_locked=True)
            .filter(pk=appointment_id)
            .first()
        )
        if appointment is None or not due(kind).filter(pk=appointment_id).exists():
            return False
        return notifications.remind(kind, appointment)
