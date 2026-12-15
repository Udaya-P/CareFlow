import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class Notification(models.Model):
    class Type(models.TextChoices):
        APPOINTMENT_BOOKED = "APPOINTMENT_BOOKED", "Appointment booked"
        APPOINTMENT_CONFIRMED = "APPOINTMENT_CONFIRMED", "Appointment confirmed"
        APPOINTMENT_CANCELLED = "APPOINTMENT_CANCELLED", "Appointment cancelled"
        APPOINTMENT_REMINDER = "APPOINTMENT_REMINDER", "Appointment reminder"
        QUEUE_UPDATE = "QUEUE_UPDATE", "Queue update"
        GENERAL = "GENERAL", "General"

    class EmailStatus(models.TextChoices):
        NONE = "NONE", "Not requested"
        PENDING = "PENDING", "Pending"
        SENT = "SENT", "Sent"
        FAILED = "FAILED", "Failed"
        SKIPPED = "SKIPPED", "Skipped"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # The user and created_at index below already covers user.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        db_index=False,
    )
    appointment = models.ForeignKey(
        "appointments.Appointment",
        on_delete=models.SET_NULL,
        related_name="notifications",
        null=True,
        blank=True,
    )
    notification_type = models.CharField(
        max_length=30, choices=Type, default=Type.GENERAL
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    # Identifies what the notification is about, such as "reminder-1h:<id>", so
    # the same one is never created twice. Null means it cannot repeat.
    event_key = models.CharField(max_length=80, null=True, blank=True, editable=False)
    email_status = models.CharField(
        max_length=10, choices=EmailStatus, default=EmailStatus.NONE, editable=False
    )
    # When a worker last took the email to send it. See email.py.
    email_claimed_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["user", "-created_at"], name="notification_user_created_idx"
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "event_key"],
                name="notification_unique_event_per_user",
                violation_error_message="This user already has this notification.",
            ),
            models.CheckConstraint(
                condition=Q(is_read=True, read_at__isnull=False)
                | Q(is_read=False, read_at__isnull=True),
                name="notification_read_at_matches_is_read",
                violation_error_message="Read notifications need a read time, and unread ones must not have one.",
            ),
        ]

    def __str__(self):
        return f"{self.get_notification_type_display()} ({self.pk})"
