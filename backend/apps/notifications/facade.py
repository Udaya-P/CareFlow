"""The one entry point that services use to tell people about changes.

See docs/design-patterns.md.
"""

from apps.ai_assistant.models import AISummary
from apps.appointments.models import Appointment, QueueEntry
from apps.notifications import content
from apps.notifications.models import Notification
from apps.notifications.strategies import NotificationFactory
from apps.realtime.events import Event, EventType
from apps.realtime.groups import ADMINS, clinic_group, user_group
from apps.realtime.publisher import publisher

# Changes that can alter how many patients are ahead of those still waiting.
MOVES_THE_QUEUE = {
    EventType.PATIENT_NO_SHOW,
    EventType.QUEUE_CALLED,
    EventType.QUEUE_SKIPPED,
    EventType.QUEUE_REJOINED,
    EventType.CONSULTATION_COMPLETED,
}


class NotificationFacade:
    """Saves notifications, queues emails and publishes events.

    Call it inside the transaction that makes the change, after the change.
    Rows are saved with that transaction. Redis is used only after it commits.
    """

    def announce(self, event_type, appointment, entry=None):
        """Tell everyone concerned about a change to a visit."""
        appointment = self._load(appointment)
        doctor = appointment.availability_slot.doctor
        patient = appointment.patient.user
        events = [
            self._event(
                event_type,
                entry or appointment,
                user_group(patient.pk),
                user_group(doctor.user_id),
                clinic_group(doctor.department.clinic_id),
                ADMINS,
            )
        ]
        for user, templates in (
            (patient, content.PATIENT_TEMPLATES),
            (doctor.user, content.DOCTOR_TEMPLATES),
        ):
            if template := templates.get(event_type):
                events += self._notify(user, template, event_type, appointment)
        if entry and event_type in MOVES_THE_QUEUE:
            events += self._position_events(entry)
        publisher.publish(*events)

    def remind(self, kind, appointment):
        """Send the patient a reminder, unless they already have this one."""
        appointment = self._load(appointment)
        events = self._notify(
            appointment.patient.user, content.REMINDER_TEMPLATE, kind, appointment
        )
        if events:
            publisher.publish(*events)
        return bool(events)

    def notifications_read(self, user, notification=None):
        """Update the unread count in the user's other tabs."""
        publisher.publish(
            self._event(
                EventType.NOTIFICATION_UPDATED, notification, user_group(user.pk)
            )
        )

    def documentation_changed(self, event_type, summary):
        """Update the assigned doctor's pages. Nobody else is told."""
        appointment = summary.medical_record.appointment
        doctor = appointment.availability_slot.doctor
        publisher.publish(
            self._event(event_type, summary, user_group(doctor.user_id))
        )

    def _load(self, appointment):
        return content.with_details(Appointment.objects).get(pk=appointment.pk)

    def _notify(self, user, template, kind, appointment):
        notification = Notification(
            user=user,
            appointment=appointment,
            notification_type=template.type,
            title=template.title,
            message=template.text.format(**content.details(appointment)),
            event_key=content.event_key(kind, appointment),
        )
        for channel in template.channels:
            if not NotificationFactory.create(channel).deliver(notification):
                return []
        return [
            self._event(
                EventType.NOTIFICATION_CREATED, notification, user_group(user.pk)
            )
        ]

    def _position_events(self, entry):
        waiting = QueueEntry.objects.filter(
            doctor=entry.doctor_id,
            queue_date=entry.queue_date,
            status=QueueEntry.Status.WAITING,
        ).exclude(pk=entry.pk)
        return [
            self._event(
                EventType.QUEUE_POSITION_CHANGED, other, user_group(patient_user_id)
            )
            for other, patient_user_id in (
                (other, other.appointment.patient.user_id)
                for other in waiting.select_related("appointment__patient")
            )
        ]

    def _event(self, event_type, record, *groups):
        resource = {
            Appointment: "appointment",
            QueueEntry: "queue_entry",
            AISummary: "ai_summary",
        }.get(type(record), "notification")
        return Event(event_type, resource, record and record.pk, groups)


notifications = NotificationFacade()
