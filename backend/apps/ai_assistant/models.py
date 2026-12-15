from django.db import models
from django.db.models import Q

from apps.common import BaseModel


class AISummary(BaseModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        GENERATED = "GENERATED", "Generated"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        FAILED = "FAILED", "Failed"

    class Failure(models.TextChoices):
        LLM_UNAVAILABLE = "LLM_UNAVAILABLE", "The AI model could not be reached"
        MODEL_MISSING = "MODEL_MISSING", "The AI model is not installed"
        TIMEOUT = "TIMEOUT", "The AI model took too long"
        INVALID_RESPONSE = "INVALID_RESPONSE", "The AI model's answer was unusable"
        INSUFFICIENT = "INSUFFICIENT", "The record has too little information"
        TOO_LONG = "TOO_LONG", "The record is too long for the AI model"
        NEEDS_REVIEW = "NEEDS_REVIEW", "The agent stopped for human review"
        VALIDATION_FAILED = "VALIDATION_FAILED", "The drafts did not pass the checks"
        RECORD_CHANGED = "RECORD_CHANGED", "The record changed during generation"
        NOT_AUTHORIZED = "NOT_AUTHORIZED", "The record could not be accessed"
        NOT_STARTED = "NOT_STARTED", "No AI worker was running"
        INTERNAL = "INTERNAL", "Something went wrong"

    medical_record = models.ForeignKey(
        "medical_records.MedicalRecord",
        on_delete=models.PROTECT,
        related_name="ai_summaries",
    )
    # The text doctors edit and approve. It starts as the rendered sections.
    summary_text = models.TextField(blank=True)
    # The agent's own output, kept unchanged when the text is edited.
    sections = models.JSONField(default=dict, blank=True)
    observations = models.JSONField(default=list, blank=True)
    steps = models.JSONField(default=list, blank=True)
    # Identifies the record's content when generation was requested. Blank for
    # summaries that the agent did not write, such as demo data.
    source_fingerprint = models.CharField(max_length=64, blank=True)
    claimed_at = models.DateTimeField(null=True, blank=True)
    run_count = models.PositiveSmallIntegerField(default=0)
    generated_at = models.DateTimeField(null=True, blank=True)
    failure_code = models.CharField(max_length=30, choices=Failure, blank=True)
    model_name = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=20, choices=Status, default=Status.PENDING)
    reviewed_by = models.ForeignKey(
        "doctors.Doctor",
        on_delete=models.PROTECT,
        related_name="reviewed_ai_summaries",
        null=True,
        blank=True,
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "AI summary"
        verbose_name_plural = "AI summaries"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    status__in=["APPROVED", "REJECTED"],
                    reviewed_by__isnull=False,
                    reviewed_at__isnull=False,
                )
                | (
                    ~Q(status__in=["APPROVED", "REJECTED"])
                    & Q(reviewed_by__isnull=True, reviewed_at__isnull=True)
                ),
                name="ai_summary_review_matches_status",
                violation_error_message="Approved and rejected summaries need a reviewer and review time, and others must not have them.",
            ),
            models.UniqueConstraint(
                fields=["medical_record"],
                condition=Q(status="PENDING") & ~Q(source_fingerprint=""),
                name="ai_summary_one_active_job_per_record",
                violation_error_message="A summary is already being generated for this record.",
            ),
        ]

    def __str__(self):
        return f"AI summary {self.pk}"
