import uuid

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.accounts.managers import UserManager
from apps.common import BaseModel


class User(AbstractUser):
    class Role(models.TextChoices):
        PATIENT = "PATIENT", "Patient"
        DOCTOR = "DOCTOR", "Doctor"
        RECEPTIONIST = "RECEPTIONIST", "Receptionist"
        ADMIN = "ADMIN", "Admin"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    role = models.CharField(max_length=20, choices=Role, default=Role.PATIENT)
    phone_number = models.CharField(max_length=20, blank=True)
    clinic = models.ForeignKey(
        "clinics.Clinic",
        on_delete=models.PROTECT,
        related_name="receptionists",
        null=True,
        blank=True,
        help_text="Required for receptionists and empty for every other role.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    class Meta(AbstractUser.Meta):
        constraints = [
            models.CheckConstraint(
                condition=Q(role="RECEPTIONIST", clinic__isnull=False)
                | (~Q(role="RECEPTIONIST") & Q(clinic__isnull=True)),
                name="user_clinic_only_for_receptionists",
                violation_error_message="Receptionists must have a clinic, and other roles must not.",
            ),
        ]

    def clean(self):
        super().clean()
        if self.role != self.Role.PATIENT and hasattr(self, "patient_profile"):
            raise ValidationError({"role": "This user has a patient profile."})
        if self.role != self.Role.DOCTOR and hasattr(self, "doctor_profile"):
            raise ValidationError({"role": "This user has a doctor profile."})


class Patient(BaseModel):
    class Gender(models.TextChoices):
        FEMALE = "FEMALE", "Female"
        MALE = "MALE", "Male"
        OTHER = "OTHER", "Other"
        UNDISCLOSED = "UNDISCLOSED", "Prefer not to say"

    class BloodGroup(models.TextChoices):
        A_POSITIVE = "A+", "A+"
        A_NEGATIVE = "A-", "A-"
        B_POSITIVE = "B+", "B+"
        B_NEGATIVE = "B-", "B-"
        AB_POSITIVE = "AB+", "AB+"
        AB_NEGATIVE = "AB-", "AB-"
        O_POSITIVE = "O+", "O+"
        O_NEGATIVE = "O-", "O-"

    user = models.OneToOneField(
        User, on_delete=models.PROTECT, related_name="patient_profile"
    )
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=20, choices=Gender, blank=True)
    blood_group = models.CharField(max_length=3, choices=BloodGroup, blank=True)
    address = models.TextField(blank=True)
    emergency_contact_name = models.CharField(max_length=150, blank=True)
    emergency_contact_number = models.CharField(max_length=20, blank=True)

    def __str__(self):
        return self.user.get_full_name() or self.user.username

    def clean(self):
        super().clean()
        if self.user_id and self.user.role != User.Role.PATIENT:
            raise ValidationError({"user": "The user must have the Patient role."})
