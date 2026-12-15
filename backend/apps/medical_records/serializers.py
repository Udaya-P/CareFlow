from rest_framework import serializers

from apps.accounts.serializers import NamedRecordSerializer
from apps.api import DateRangeSerializer, StrictSerializer
from apps.appointments.serializers import (
    AppointmentDoctorSerializer,
    AppointmentPatientSerializer,
)
from apps.medical_records.models import MedicalRecord, Prescription

MAX_TEXT = 5000


class PrescriptionSerializer(serializers.ModelSerializer):
    medical_record_id = serializers.UUIDField()

    class Meta:
        model = Prescription
        fields = [
            "id",
            "medical_record_id",
            "medication_name",
            "dosage",
            "frequency",
            "duration",
            "instructions",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


# What patients receive. It must never include clinical_notes.
class PatientMedicalRecordSerializer(serializers.ModelSerializer):
    appointment_id = serializers.UUIDField()
    visit_time = serializers.DateTimeField(
        source="appointment.availability_slot.start_time"
    )
    doctor = AppointmentDoctorSerializer(source="appointment.availability_slot.doctor")
    clinic = NamedRecordSerializer(
        source="appointment.availability_slot.doctor.department.clinic"
    )
    prescriptions = PrescriptionSerializer(many=True)

    class Meta:
        model = MedicalRecord
        fields = [
            "id",
            "appointment_id",
            "visit_time",
            "doctor",
            "clinic",
            "symptoms",
            "diagnosis",
            "treatment_plan",
            "follow_up_date",
            "prescriptions",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class DoctorMedicalRecordSerializer(PatientMedicalRecordSerializer):
    patient = AppointmentPatientSerializer(source="appointment.patient")

    class Meta(PatientMedicalRecordSerializer.Meta):
        fields = [
            *PatientMedicalRecordSerializer.Meta.fields,
            "patient",
            "clinical_notes",
        ]
        read_only_fields = fields


class MedicalRecordFilterSerializer(DateRangeSerializer):
    """Dates are the visit's, not the record's."""

    appointment = serializers.UUIDField(required=False)
    patient = serializers.UUIDField(required=False)


def optional_text():
    return serializers.CharField(required=False, allow_blank=True, max_length=MAX_TEXT)


class MedicalRecordUpdateSerializer(StrictSerializer):
    symptoms = optional_text()
    clinical_notes = serializers.CharField(max_length=MAX_TEXT)
    diagnosis = optional_text()
    treatment_plan = optional_text()
    follow_up_date = serializers.DateField(required=False, allow_null=True)


class MedicalRecordCreateSerializer(MedicalRecordUpdateSerializer):
    appointment_id = serializers.UUIDField()


class PrescriptionInputSerializer(StrictSerializer):
    medication_name = serializers.CharField(max_length=200)
    dosage = serializers.CharField(max_length=100)
    frequency = serializers.CharField(max_length=100)
    duration = serializers.CharField(max_length=100)
    instructions = optional_text()
