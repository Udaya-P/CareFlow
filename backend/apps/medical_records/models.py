from django.db import models

from apps.common import BaseModel


class MedicalRecord(BaseModel):
    appointment = models.OneToOneField(
        "appointments.Appointment",
        on_delete=models.PROTECT,
        related_name="medical_record",
    )
    symptoms = models.TextField(blank=True)
    clinical_notes = models.TextField()
    diagnosis = models.TextField(blank=True)
    treatment_plan = models.TextField(blank=True)
    follow_up_date = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"Medical record {self.pk}"


class Prescription(BaseModel):
    medical_record = models.ForeignKey(
        MedicalRecord, on_delete=models.PROTECT, related_name="prescriptions"
    )
    medication_name = models.CharField(max_length=200)
    dosage = models.CharField(max_length=100)
    frequency = models.CharField(max_length=100)
    duration = models.CharField(max_length=100)
    instructions = models.TextField(blank=True)

    def __str__(self):
        return f"Prescription {self.pk}"
