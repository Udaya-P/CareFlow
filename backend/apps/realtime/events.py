"""What happened, in the smallest form that tells a client to load data again.

An event never contains names, reasons or clinical data. Clients use it only as
a signal to call the REST API, which checks what they may see.
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from django.utils import timezone


class EventType(StrEnum):
    APPOINTMENT_BOOKED = "appointment.booked"
    APPOINTMENT_CONFIRMED = "appointment.confirmed"
    APPOINTMENT_CANCELLED = "appointment.cancelled"
    APPOINTMENT_RESCHEDULED = "appointment.rescheduled"
    PATIENT_CHECKED_IN = "appointment.checked_in"
    PATIENT_NO_SHOW = "appointment.no_show"
    QUEUE_CALLED = "queue.called"
    QUEUE_SKIPPED = "queue.skipped"
    QUEUE_REJOINED = "queue.rejoined"
    QUEUE_POSITION_CHANGED = "queue.position_changed"
    CONSULTATION_STARTED = "consultation.started"
    CONSULTATION_COMPLETED = "consultation.completed"
    DOCUMENTATION_REQUESTED = "documentation.requested"
    DOCUMENTATION_PROGRESS = "documentation.progress"
    DOCUMENTATION_COMPLETED = "documentation.completed"
    DOCUMENTATION_FAILED = "documentation.failed"
    DOCUMENTATION_APPROVED = "documentation.approved"
    DOCUMENTATION_REJECTED = "documentation.rejected"
    NOTIFICATION_CREATED = "notification.created"
    NOTIFICATION_UPDATED = "notification.updated"


@dataclass(frozen=True)
class Event:
    type: EventType
    resource: str
    resource_id: uuid.UUID | None
    # Where the event goes. Clients never receive this.
    groups: tuple[str, ...]
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    occurred_at: datetime = field(default_factory=timezone.now)

    def payload(self):
        return {
            "id": str(self.id),
            "type": str(self.type),
            "resource": self.resource,
            "resource_id": self.resource_id and str(self.resource_id),
            "occurred_at": self.occurred_at.isoformat(),
        }
