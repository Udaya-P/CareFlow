from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from apps.accounts.serializers import NamedRecordSerializer
from apps.api import DateRangeSerializer, StrictSerializer
from apps.doctors import services
from apps.doctors.models import AvailabilitySlot, Doctor

WEEKDAYS = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
DEFAULT_AVAILABILITY_DAYS = 7
MAX_AVAILABILITY_DAYS = 31


class DoctorSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="user.get_full_name", read_only=True)
    department = NamedRecordSerializer(read_only=True)
    clinic = NamedRecordSerializer(source="department.clinic", read_only=True)

    class Meta:
        model = Doctor
        fields = [
            "id",
            "name",
            "specialization",
            "qualification",
            "years_of_experience",
            "consultation_fee",
            "is_available",
            "department",
            "clinic",
        ]
        read_only_fields = fields
        extra_kwargs = {
            "is_available": {
                "help_text": "Whether the doctor accepts new bookings. It does not "
                "say whether a slot is free."
            }
        }


class DoctorFilterSerializer(serializers.Serializer):
    clinic = serializers.UUIDField(required=False)
    department = serializers.UUIDField(required=False)
    specialization = serializers.CharField(
        required=False, max_length=100, help_text="Exact match, ignoring case."
    )
    is_available = serializers.BooleanField(required=False)
    search = serializers.CharField(
        required=False, max_length=100, help_text="Part of the doctor's name."
    )


class AvailableSlotSerializer(serializers.ModelSerializer):
    class Meta:
        model = AvailabilitySlot
        fields = ["id", "start_time", "end_time"]
        read_only_fields = fields


class AvailabilityFilterSerializer(DateRangeSerializer):
    """Defaults to 7 days from today, or from date_from. At most 31 days."""

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if "date_from" not in attrs:
            attrs["date_from"] = min(
                timezone.localdate(), attrs.get("date_to", timezone.localdate())
            )
        attrs.setdefault(
            "date_to",
            attrs["date_from"] + timedelta(days=DEFAULT_AVAILABILITY_DAYS - 1),
        )
        days = (attrs["date_to"] - attrs["date_from"]).days + 1
        if days > MAX_AVAILABILITY_DAYS:
            raise serializers.ValidationError(
                {"date_to": [f"Request at most {MAX_AVAILABILITY_DAYS} days."]}
            )
        return attrs


class ManagedSlotSerializer(serializers.ModelSerializer):
    is_booked = serializers.BooleanField(read_only=True)

    class Meta:
        model = AvailabilitySlot
        fields = ["id", "start_time", "end_time", "is_active", "is_booked"]
        read_only_fields = fields


class ManagedSlotFilterSerializer(DateRangeSerializer):
    """Without date_from or date_to, the list starts from today."""

    is_active = serializers.BooleanField(required=False)
    is_booked = serializers.BooleanField(required=False)


class SlotInputSerializer(StrictSerializer):
    """Times without an offset are read as Asia/Kolkata."""

    start_time = serializers.DateTimeField()
    end_time = serializers.DateTimeField()


class SessionSerializer(StrictSerializer):
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()

    def validate(self, attrs):
        if attrs["end_time"] <= attrs["start_time"]:
            raise serializers.ValidationError(
                {"end_time": ["End time must be after start time."]}
            )
        return attrs


class BulkSlotSerializer(StrictSerializer):
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    sessions = SessionSerializer(many=True, allow_empty=False, max_length=6)
    slot_duration_minutes = serializers.IntegerField(
        default=30,
        min_value=services.MIN_SLOT_MINUTES,
        max_value=services.MAX_SLOT_MINUTES,
    )
    weekdays = serializers.ListField(
        child=serializers.ChoiceField(choices=WEEKDAYS),
        required=False,
        allow_empty=False,
        help_text="Only create slots on these days. Every day by default.",
    )

    def validate(self, attrs):
        latest = timezone.localdate() + timedelta(days=services.MAX_DAYS_AHEAD)
        if attrs["start_date"] < timezone.localdate():
            raise serializers.ValidationError(
                {"start_date": ["Slots cannot be created in the past."]}
            )
        if attrs["end_date"] < attrs["start_date"]:
            raise serializers.ValidationError(
                {"end_date": ["The end date must not be before the start date."]}
            )
        if attrs["end_date"] > latest:
            raise serializers.ValidationError(
                {"end_date": [services.TOO_FAR_AHEAD_MESSAGE]}
            )
        days = (attrs["end_date"] - attrs["start_date"]).days + 1
        if days > services.MAX_BULK_DAYS:
            raise serializers.ValidationError(
                {"end_date": [f"Use at most {services.MAX_BULK_DAYS} days."]}
            )
        sessions = sorted(attrs["sessions"], key=lambda s: s["start_time"])
        for earlier, later in zip(sessions, sessions[1:]):
            if later["start_time"] < earlier["end_time"]:
                raise serializers.ValidationError(
                    {"sessions": ["Sessions must not overlap."]}
                )
        attrs["sessions"] = sessions
        attrs["weekdays"] = {
            WEEKDAYS.index(day) for day in attrs.get("weekdays", WEEKDAYS)
        }
        return attrs


class BulkSlotResultSerializer(serializers.Serializer):
    created = serializers.IntegerField()
    slots = AvailableSlotSerializer(many=True)
