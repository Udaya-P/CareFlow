import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from apps.common import BaseModel


class Appointment(models.Model):
    class Status(models.TextChoices):
        BOOKED = "BOOKED", "Booked"
        CONFIRMED = "CONFIRMED", "Confirmed"
        CHECKED_IN = "CHECKED_IN", "Checked in"
        IN_PROGRESS = "IN_PROGRESS", "In progress"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        NO_SHOW = "NO_SHOW", "No show"

    # Must match the appointment_one_booking_per_slot constraint below.
    SLOT_RELEASING_STATUSES = (Status.CANCELLED, Status.NO_SHOW)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # The patient and booked_at index below already covers patient.
    patient = models.ForeignKey(
        "accounts.Patient",
        on_delete=models.PROTECT,
        related_name="appointments",
        db_index=False,
    )
    availability_slot = models.ForeignKey(
        "doctors.AvailabilitySlot",
        on_delete=models.PROTECT,
        related_name="appointments",
    )
    reason_for_visit = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status, default=Status.BOOKED)
    booked_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-booked_at"]
        indexes = [
            models.Index(
                fields=["patient", "-booked_at"], name="appointment_patient_booked_idx"
            ),
        ]
        constraints = [
            # Cancelled and no-show appointments stay as history and release
            # the slot. Every other status, including COMPLETED, occupies it.
            models.UniqueConstraint(
                fields=["availability_slot"],
                condition=~Q(status__in=["CANCELLED", "NO_SHOW"]),
                name="appointment_one_booking_per_slot",
                violation_error_message="This slot is already booked.",
            ),
            models.CheckConstraint(
                condition=Q(status="CANCELLED", cancelled_at__isnull=False)
                | (~Q(status="CANCELLED") & Q(cancelled_at__isnull=True)),
                name="appointment_cancelled_at_matches_status",
                violation_error_message="Cancelled appointments need a cancellation time, and others must not have one.",
            ),
        ]

    def __str__(self):
        return f"Appointment {self.pk}"


class QueueEntry(BaseModel):
    class Status(models.TextChoices):
        WAITING = "WAITING", "Waiting"
        CALLED = "CALLED", "Called"
        IN_CONSULTATION = "IN_CONSULTATION", "In consultation"
        COMPLETED = "COMPLETED", "Completed"
        SKIPPED = "SKIPPED", "Skipped"

    appointment = models.OneToOneField(
        Appointment, on_delete=models.PROTECT, related_name="queue_entry"
    )
    # Copied from the appointment's slot because a unique constraint cannot
    # span tables. The token constraint below already indexes it.
    doctor = models.ForeignKey(
        "doctors.Doctor",
        on_delete=models.PROTECT,
        related_name="queue_entries",
        db_index=False,
    )
    queue_date = models.DateField()
    token_number = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=Status, default=Status.WAITING)
    checked_in_at = models.DateTimeField()
    consultation_started_at = models.DateTimeField(null=True, blank=True)
    consultation_completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name_plural = "queue entries"
        ordering = ["queue_date", "token_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["doctor", "queue_date", "token_number"],
                name="queue_unique_token_per_doctor_day",
                violation_error_message="This token is already used for this doctor on this date.",
            ),
            models.CheckConstraint(
                condition=Q(token_number__gte=1),
                name="queue_token_at_least_one",
                violation_error_message="Token numbers start at 1.",
            ),
            models.CheckConstraint(
                condition=Q(
                    status__in=["IN_CONSULTATION", "COMPLETED"],
                    consultation_started_at__isnull=False,
                )
                | (
                    ~Q(status__in=["IN_CONSULTATION", "COMPLETED"])
                    & Q(consultation_started_at__isnull=True)
                ),
                name="queue_started_at_matches_status",
                violation_error_message="A start time is required once a consultation starts, and not allowed before.",
            ),
            models.CheckConstraint(
                condition=Q(status="COMPLETED", consultation_completed_at__isnull=False)
                | (~Q(status="COMPLETED") & Q(consultation_completed_at__isnull=True)),
                name="queue_completed_at_matches_status",
                violation_error_message="A completion time is required for completed entries, and not allowed for others.",
            ),
            models.CheckConstraint(
                condition=Q(consultation_started_at__isnull=True)
                | Q(consultation_started_at__gte=F("checked_in_at")),
                name="queue_started_after_check_in",
                violation_error_message="A consultation cannot start before check-in.",
            ),
            models.CheckConstraint(
                condition=Q(consultation_completed_at__isnull=True)
                | Q(consultation_completed_at__gte=F("consultation_started_at")),
                name="queue_completed_after_start",
                violation_error_message="A consultation cannot finish before it starts.",
            ),
        ]

    def __str__(self):
        return f"Token {self.token_number} on {self.queue_date}"

    def clean(self):
        super().clean()
        if not self.appointment_id or not self.doctor_id:
            return
        if self.doctor_id != self.appointment.availability_slot.doctor_id:
            raise ValidationError(
                {"doctor": "The doctor must match the appointment's doctor."}
            )
