from django.core.exceptions import ValidationError
from django.db import models

from apps.common import BaseModel


class Clinic(BaseModel):
    name = models.CharField(max_length=150)
    branch_code = models.CharField(max_length=20, unique=True)
    address = models.TextField()
    city = models.CharField(max_length=100)
    phone_number = models.CharField(max_length=20)
    email = models.EmailField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Department(BaseModel):
    # The unique constraint below already indexes clinic as its first column.
    clinic = models.ForeignKey(
        Clinic, on_delete=models.PROTECT, related_name="departments", db_index=False
    )
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "name"],
                name="department_unique_name_per_clinic",
                violation_error_message="This clinic already has a department with this name.",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.clinic})"

    def clean(self):
        super().clean()
        if self._state.adding or not self.clinic_id:
            return

        # A doctor's clinic comes from the department, so moving the department
        # would also move the past appointments of its doctors.
        changes_clinic = (
            Department.objects.filter(pk=self.pk)
            .exclude(clinic_id=self.clinic_id)
            .exists()
        )
        if (
            changes_clinic
            and self.doctors.filter(availability_slots__isnull=False).exists()
        ):
            raise ValidationError(
                {
                    "clinic": "A department whose doctors have availability slots "
                    "cannot move to another clinic."
                }
            )
