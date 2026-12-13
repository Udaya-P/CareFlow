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

    medical_record = models.ForeignKey(
        "medical_records.MedicalRecord",
        on_delete=models.PROTECT,
        related_name="ai_summaries",
    )
    summary_text = models.TextField(blank=True)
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
        ]

    def __str__(self):
        return f"AI summary {self.pk}"
