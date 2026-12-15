from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from apps.api import DateRangeSerializer
from apps.appointments.models import Appointment

DEFAULT_DAYS = 30
MAX_DAYS = 366


class PeriodSerializer(DateRangeSerializer):
    """Both dates are included. The default is 30 days, ending today."""

    def validate(self, attrs):
        attrs = super().validate(attrs)
        span = timedelta(days=DEFAULT_DAYS - 1)
        if "date_to" not in attrs:
            start = attrs.get("date_from")
            attrs["date_to"] = start + span if start else timezone.localdate()
        attrs.setdefault("date_from", attrs["date_to"] - span)
        if (attrs["date_to"] - attrs["date_from"]).days >= MAX_DAYS:
            raise serializers.ValidationError(
                {"date_to": [f"Choose at most {MAX_DAYS} days."]}
            )
        return attrs


class AdminFilterSerializer(PeriodSerializer):
    clinic = serializers.UUIDField(required=False)
    department = serializers.UUIDField(required=False)
    doctor = serializers.UUIDField(required=False)


# The serializers below only describe the responses in the API schema.


def percent(help_text):
    return serializers.FloatField(allow_null=True, help_text=help_text)


class SummarySerializer(serializers.Serializer):
    total = serializers.IntegerField()
    completed = serializers.IntegerField()
    cancelled = serializers.IntegerField(help_text="Includes rescheduled visits.")
    rescheduled = serializers.IntegerField(help_text="Part of cancelled.")
    no_show = serializers.IntegerField()
    upcoming = serializers.IntegerField(help_text="Booked or confirmed, in the future.")
    unresolved = serializers.IntegerField(
        help_text="Booked or confirmed, but the time has passed."
    )
    cancellation_rate = percent("Cancelled out of all visits.")
    no_show_rate = percent("No-shows out of no-shows and patients who arrived.")
    average_waiting_minutes = serializers.FloatField(allow_null=True)
    waiting_visits = serializers.IntegerField(help_text="Visits in the average.")
    average_consultation_minutes = serializers.FloatField(allow_null=True)
    consultation_visits = serializers.IntegerField(help_text="Visits in the average.")
    occupied_slots = serializers.IntegerField()
    offered_slots = serializers.IntegerField()
    slot_utilization = percent("Occupied out of offered slots that have started.")


class DocumentationSerializer(serializers.Serializer):
    requested = serializers.IntegerField()
    generated = serializers.IntegerField(help_text="Includes reviewed drafts.")
    approved = serializers.IntegerField()
    rejected = serializers.IntegerField()
    failed = serializers.IntegerField()


class VisitCountsSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    completed = serializers.IntegerField()
    cancelled = serializers.IntegerField()
    no_show = serializers.IntegerField()


class DailySerializer(VisitCountsSerializer):
    date = serializers.DateField()


class StatusCountSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Appointment.Status.choices)
    count = serializers.IntegerField()


class DoctorAnalyticsSerializer(serializers.Serializer):
    date_from = serializers.DateField()
    date_to = serializers.DateField()
    summary = SummarySerializer()
    documentation = DocumentationSerializer()
    daily = DailySerializer(many=True)
    statuses = StatusCountSerializer(many=True)


class ClinicVisitsSerializer(VisitCountsSerializer):
    id = serializers.UUIDField()
    name = serializers.CharField()


class DepartmentVisitsSerializer(ClinicVisitsSerializer):
    clinic = serializers.CharField()


class DoctorVisitsSerializer(DepartmentVisitsSerializer):
    department = serializers.CharField()


class AdminAnalyticsSerializer(DoctorAnalyticsSerializer):
    clinics = ClinicVisitsSerializer(many=True)
    departments = DepartmentVisitsSerializer(many=True)
    doctors = DoctorVisitsSerializer(many=True)
