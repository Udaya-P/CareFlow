from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeOperators
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Func, Q
from django.utils.timezone import localtime

from apps.accounts.models import User
from apps.common import BaseModel


class Doctor(BaseModel):
    user = models.OneToOneField(
        User, on_delete=models.PROTECT, related_name="doctor_profile"
    )
    department = models.ForeignKey(
        "clinics.Department", on_delete=models.PROTECT, related_name="doctors"
    )
    specialization = models.CharField(max_length=100)
    qualification = models.CharField(max_length=200)
    registration_number = models.CharField(max_length=50, unique=True)
    years_of_experience = models.PositiveSmallIntegerField(default=0)
    consultation_fee = models.DecimalField(max_digits=10, decimal_places=2)
    is_available = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(consultation_fee__gte=0),
                name="doctor_consultation_fee_not_negative",
                violation_error_message="The consultation fee cannot be negative.",
            ),
        ]

    def __str__(self):
        return f"Dr. {self.user.get_full_name() or self.user.username}"

    def clean(self):
        super().clean()
        if self.user_id and self.user.role != User.Role.DOCTOR:
            raise ValidationError({"user": "The user must have the Doctor role."})
        self._check_clinic_is_unchanged()

    def _check_clinic_is_unchanged(self):
        if self._state.adding or not self.department_id:
            return

        # Appointments derive their clinic from the doctor's department, so a
        # transfer would also move past appointments to the new clinic.
        changes_clinic = (
            Doctor.objects.filter(pk=self.pk)
            .exclude(department__clinic_id=self.department.clinic_id)
            .exists()
        )
        if changes_clinic and self.availability_slots.exists():
            raise ValidationError(
                {
                    "department": "A doctor with availability slots cannot move "
                    "to another clinic."
                }
            )


class AvailabilitySlot(BaseModel):
    # The unique constraint below already indexes doctor as its first column.
    doctor = models.ForeignKey(
        Doctor,
        on_delete=models.PROTECT,
        related_name="availability_slots",
        db_index=False,
    )
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["start_time"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")),
                name="slot_end_after_start",
                violation_error_message="End time must be after start time.",
            ),
            models.UniqueConstraint(
                fields=["doctor", "start_time", "end_time"],
                name="slot_unique_per_doctor",
                violation_error_message="This doctor already has an identical slot.",
            ),
            # Ranges include the start and exclude the end, so back-to-back
            # slots do not overlap. Needs the btree_gist extension.
            ExclusionConstraint(
                name="slot_no_overlap_per_doctor",
                expressions=[
                    ("doctor", RangeOperators.EQUAL),
                    (
                        Func(
                            "start_time",
                            "end_time",
                            function="TSTZRANGE",
                            output_field=DateTimeRangeField(),
                        ),
                        RangeOperators.OVERLAPS,
                    ),
                ],
                condition=Q(is_active=True),
                violation_error_message="This slot overlaps another active slot for this doctor.",
            ),
        ]

    def __str__(self):
        return f"{self.doctor}, {localtime(self.start_time):%Y-%m-%d %H:%M}"

    def clean(self):
        super().clean()
        # PostgreSQL cannot build a reversed range, so report this before the
        # overlap constraint is validated.
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError({"end_time": "End time must be after start time."})
