"""Small helpers shared by the API apps."""

from contextlib import contextmanager
from datetime import datetime, time, timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse
from rest_framework import serializers, status
from rest_framework.exceptions import APIException
from rest_framework.pagination import PageNumberPagination

INVALID_INPUT = OpenApiResponse(description="The request data is not valid.")
UNAUTHORIZED = OpenApiResponse(description="A valid access token is required.")
FORBIDDEN = OpenApiResponse(description="Your role cannot perform this operation.")
NOT_FOUND = OpenApiResponse(
    description="The record does not exist or you cannot reach it."
)
CONFLICT = OpenApiResponse(
    description="The request conflicts with the current state of the schedule."
)


class Conflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "The request conflicts with the current state."
    default_code = "conflict"


@contextmanager
def atomic_or_conflict(messages):
    """Run a transaction, reporting known constraint violations as a 409.

    `messages` maps constraint names to messages. The error is caught outside
    the atomic block, because PostgreSQL rejects further queries inside it.
    """
    try:
        with transaction.atomic():
            yield
    except IntegrityError as error:
        diagnostics = getattr(error.__cause__, "diag", None)
        message = messages.get(getattr(diagnostics, "constraint_name", None))
        if message is None:
            raise
        raise Conflict(message) from None


class StandardPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class StrictSerializer(serializers.Serializer):
    """Refuse unexpected fields, such as patient_id, instead of ignoring them."""

    def to_internal_value(self, data):
        if isinstance(data, dict):
            unexpected = set(data) - set(self.fields)
            if unexpected:
                raise serializers.ValidationError(
                    {
                        str(name): ["This field is not allowed."]
                        for name in sorted(unexpected, key=str)
                    }
                )
        return super().to_internal_value(data)


class DateRangeSerializer(serializers.Serializer):
    date_from = serializers.DateField(
        required=False, help_text="First date to include, in Asia/Kolkata."
    )
    date_to = serializers.DateField(
        required=False, help_text="Last date to include, in Asia/Kolkata."
    )

    def validate(self, attrs):
        for name, date in attrs.items():
            # Dates near the calendar limits cannot be converted to UTC.
            if name in ("date_from", "date_to") and not 2000 <= date.year <= 2100:
                raise serializers.ValidationError({name: ["Use a year 2000–2100."]})
        if attrs.get("date_from") and attrs.get("date_to"):
            if attrs["date_to"] < attrs["date_from"]:
                raise serializers.ValidationError(
                    {"date_to": ["The end date must not be before the start date."]}
                )
        return attrs


def read_filters(serializer_class, request):
    # A plain dict, because a missing boolean in a QueryDict is read as False.
    serializer = serializer_class(data=request.query_params.dict())
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def start_of_day(date):
    return timezone.make_aware(datetime.combine(date, time.min))


def filter_by_date(queryset, field, date_from=None, date_to=None):
    """Keep rows whose timestamp falls on the given local dates, inclusive."""
    if date_from:
        queryset = queryset.filter(**{f"{field}__gte": start_of_day(date_from)})
    if date_to:
        next_day = date_to + timedelta(days=1)
        queryset = queryset.filter(**{f"{field}__lt": start_of_day(next_day)})
    return queryset
