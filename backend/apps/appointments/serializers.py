from rest_framework import serializers

from apps.accounts.models import User
from apps.accounts.serializers import NamedRecordSerializer
from apps.api import DateRangeSerializer, StrictSerializer
from apps.appointments.models import Appointment


class AppointmentDoctorSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField(source="user.get_full_name")
    specialization = serializers.CharField()


class AppointmentPatientSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField(source="user.get_full_name")


class AppointmentPatientContactSerializer(AppointmentPatientSerializer):
    phone_number = serializers.CharField(source="user.phone_number")


# Fields every role may see. The role serializers below add the rest.
class AppointmentSerializer(serializers.ModelSerializer):
    start_time = serializers.DateTimeField(source="availability_slot.start_time")
    end_time = serializers.DateTimeField(source="availability_slot.end_time")
    doctor = AppointmentDoctorSerializer(source="availability_slot.doctor")
    department = NamedRecordSerializer(source="availability_slot.doctor.department")
    clinic = NamedRecordSerializer(source="availability_slot.doctor.department.clinic")
    consultation_fee = serializers.DecimalField(
        source="availability_slot.doctor.consultation_fee",
        max_digits=10,
        decimal_places=2,
        help_text="The doctor's current fee.",
    )

    class Meta:
        model = Appointment
        fields = [
            "id",
            "status",
            "start_time",
            "end_time",
            "doctor",
            "department",
            "clinic",
            "consultation_fee",
            "booked_at",
            "cancelled_at",
        ]
        read_only_fields = fields


# The two reasons can contain health details, so staff never receive them.
REASON_FIELDS = ["reason_for_visit", "cancellation_reason"]


class PatientAppointmentSerializer(AppointmentSerializer):
    class Meta(AppointmentSerializer.Meta):
        fields = [*AppointmentSerializer.Meta.fields, *REASON_FIELDS]
        read_only_fields = fields


class DoctorAppointmentSerializer(AppointmentSerializer):
    patient = AppointmentPatientSerializer()

    class Meta(AppointmentSerializer.Meta):
        fields = [*AppointmentSerializer.Meta.fields, "patient", *REASON_FIELDS]
        read_only_fields = fields


class StaffAppointmentSerializer(AppointmentSerializer):
    patient = AppointmentPatientContactSerializer()

    class Meta(AppointmentSerializer.Meta):
        fields = [*AppointmentSerializer.Meta.fields, "patient"]
        read_only_fields = fields


SERIALIZER_FOR_ROLE = {
    User.Role.PATIENT: PatientAppointmentSerializer,
    User.Role.DOCTOR: DoctorAppointmentSerializer,
    User.Role.RECEPTIONIST: StaffAppointmentSerializer,
    User.Role.ADMIN: StaffAppointmentSerializer,
}


class AppointmentFilterSerializer(DateRangeSerializer):
    status = serializers.ChoiceField(choices=Appointment.Status, required=False)
    clinic = serializers.UUIDField(required=False)
    doctor = serializers.UUIDField(required=False)


class BookingSerializer(StrictSerializer):
    slot_id = serializers.UUIDField()
    reason = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=1000
    )


class ReasonSerializer(StrictSerializer):
    reason = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=500,
        help_text="Optional for patients, required for receptionists and admins.",
    )

    def validate(self, attrs):
        role = self.context["request"].user.role
        if not attrs["reason"] and role != User.Role.PATIENT:
            raise serializers.ValidationError({"reason": ["Staff must give a reason."]})
        return attrs


class CancelSerializer(ReasonSerializer):
    pass


class RescheduleSerializer(ReasonSerializer):
    new_slot_id = serializers.UUIDField()
