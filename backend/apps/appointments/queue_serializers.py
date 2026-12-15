from rest_framework import serializers

from apps.accounts.models import User
from apps.accounts.serializers import NamedRecordSerializer
from apps.api import StrictSerializer
from apps.appointments.models import QueueEntry
from apps.appointments.serializers import (
    AppointmentDoctorSerializer,
    AppointmentPatientSerializer,
)


# What patients see about their own entry. Nothing identifies other patients.
class QueueEntrySerializer(serializers.ModelSerializer):
    appointment_id = serializers.UUIDField()
    start_time = serializers.DateTimeField(
        source="appointment.availability_slot.start_time",
        help_text="The scheduled time.",
    )
    doctor = AppointmentDoctorSerializer()
    department = NamedRecordSerializer(source="doctor.department")
    clinic = NamedRecordSerializer(source="doctor.department.clinic")
    patients_ahead = serializers.IntegerField(
        allow_null=True,
        help_text="Earlier waiting tokens plus anyone with the doctor. Only for "
        "waiting entries.",
    )

    class Meta:
        model = QueueEntry
        fields = [
            "id",
            "appointment_id",
            "token_number",
            "queue_date",
            "status",
            "patients_ahead",
            "start_time",
            "doctor",
            "department",
            "clinic",
            "checked_in_at",
            "consultation_started_at",
            "consultation_completed_at",
        ]
        read_only_fields = fields


class StaffQueueEntrySerializer(QueueEntrySerializer):
    patient = AppointmentPatientSerializer(source="appointment.patient")

    class Meta(QueueEntrySerializer.Meta):
        fields = [*QueueEntrySerializer.Meta.fields, "patient"]
        read_only_fields = fields


class QueueFilterSerializer(serializers.Serializer):
    date = serializers.DateField(required=False, help_text="Today by default.")
    doctor = serializers.UUIDField(required=False)
    clinic = serializers.UUIDField(required=False)
    department = serializers.UUIDField(required=False)
    status = serializers.ChoiceField(choices=QueueEntry.Status, required=False)


class CallNextSerializer(StrictSerializer):
    doctor = serializers.UUIDField(
        required=False,
        help_text="Required for receptionists and admins. Doctors must leave it out.",
    )

    def validate(self, attrs):
        is_doctor = self.context["request"].user.role == User.Role.DOCTOR
        if is_doctor and "doctor" in attrs:
            raise serializers.ValidationError(
                {"doctor": ["Doctors can only use their own queue."]}
            )
        if not is_doctor and "doctor" not in attrs:
            raise serializers.ValidationError({"doctor": ["Choose a doctor."]})
        return attrs
