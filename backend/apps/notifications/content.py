"""What notifications say, who receives them and how.

Only operational details belong here. Never add a visit reason, cancellation
reason, diagnosis, prescription or clinical note.
"""

from dataclasses import dataclass
from datetime import timedelta

from django.utils import timezone
from django.utils.formats import date_format

from apps.appointments.models import Appointment
from apps.notifications.models import Notification
from apps.realtime.events import EventType

Type = Notification.Type
Status = Appointment.Status

IN_APP = "IN_APP"
EMAIL = "EMAIL"
UPCOMING = (Status.BOOKED, Status.CONFIRMED)

# How long before the visit each reminder is due.
REMINDERS = {
    "reminder-24h": timedelta(hours=24),
    "reminder-1h": timedelta(hours=1),
}


@dataclass(frozen=True)
class Template:
    type: str
    title: str
    text: str
    # The channels are used in this order. Email needs the in-app notification.
    channels: tuple[str, ...] = (IN_APP,)
    # An email is sent only while the appointment has one of these statuses.
    email_while: tuple[str, ...] = ()


BOTH = (IN_APP, EMAIL)

PATIENT_TEMPLATES = {
    EventType.APPOINTMENT_BOOKED: Template(
        Type.APPOINTMENT_BOOKED,
        "Appointment booked",
        "Your appointment with {doctor} at {clinic} is booked for {time}. "
        "The clinic will confirm it.",
        BOTH,
        UPCOMING,
    ),
    EventType.APPOINTMENT_CONFIRMED: Template(
        Type.APPOINTMENT_CONFIRMED,
        "Appointment confirmed",
        "Your appointment with {doctor} at {clinic} on {time} is confirmed.",
        BOTH,
        (Status.CONFIRMED,),
    ),
    EventType.APPOINTMENT_CANCELLED: Template(
        Type.APPOINTMENT_CANCELLED,
        "Appointment cancelled",
        "Your appointment with {doctor} at {clinic} on {time} is cancelled.",
        BOTH,
        (Status.CANCELLED,),
    ),
    EventType.APPOINTMENT_RESCHEDULED: Template(
        Type.APPOINTMENT_BOOKED,
        "Appointment rescheduled",
        "Your appointment with {doctor} at {clinic} has moved to {time}. "
        "The clinic will confirm the new time.",
        BOTH,
        UPCOMING,
    ),
    EventType.PATIENT_CHECKED_IN: Template(
        Type.QUEUE_UPDATE,
        "You are checked in",
        "You are in the queue for {doctor}. Open My queue to follow your token.",
    ),
    EventType.QUEUE_CALLED: Template(
        Type.QUEUE_UPDATE,
        "It is your turn",
        "{doctor} is ready for you. Please go in.",
    ),
    EventType.CONSULTATION_COMPLETED: Template(
        Type.GENERAL,
        "Visit completed",
        "Your visit with {doctor} is complete. Your medical record is ready.",
    ),
}

DOCTOR_TEMPLATES = {
    EventType.APPOINTMENT_BOOKED: Template(
        Type.APPOINTMENT_BOOKED,
        "New appointment",
        "{patient} booked an appointment for {time}.",
    ),
    EventType.APPOINTMENT_CANCELLED: Template(
        Type.APPOINTMENT_CANCELLED,
        "Appointment cancelled",
        "The appointment with {patient} on {time} is cancelled.",
    ),
    EventType.APPOINTMENT_RESCHEDULED: Template(
        Type.APPOINTMENT_BOOKED,
        "Appointment rescheduled",
        "The appointment with {patient} has moved to {time}.",
    ),
}

REMINDER_TEMPLATE = Template(
    Type.APPOINTMENT_REMINDER,
    "Appointment reminder",
    "You have an appointment with {doctor} at {clinic} on {time}.",
    BOTH,
    UPCOMING,
)

# The part of an event key before the colon, for choosing the template again.
PATIENT_TEMPLATES_BY_KIND = {
    **{str(kind): template for kind, template in PATIENT_TEMPLATES.items()},
    **dict.fromkeys(REMINDERS, REMINDER_TEMPLATE),
}


def event_key(kind, appointment):
    # A patient who is skipped and called again must hear about it again.
    if kind == EventType.QUEUE_CALLED:
        return None
    return f"{kind}:{appointment.pk}"


def display_name(user):
    return user.get_full_name() or user.username


def format_time(moment):
    return date_format(timezone.localtime(moment), "D j M Y, g:i A")


def details(appointment):
    """Values for the templates. Load the appointment with its relations."""
    slot = appointment.availability_slot
    return {
        "doctor": f"Dr. {display_name(slot.doctor.user)}",
        "patient": display_name(appointment.patient.user),
        "clinic": slot.doctor.department.clinic.name,
        "time": format_time(slot.start_time),
    }


def with_details(appointments):
    return appointments.select_related(
        "patient__user",
        "availability_slot__doctor__user",
        "availability_slot__doctor__department__clinic",
    )
