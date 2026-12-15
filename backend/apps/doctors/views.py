from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.authorization import managed_slots_for
from apps.accounts.permissions import IsDoctor, IsInUserScope
from apps.api import (
    CONFLICT,
    FORBIDDEN,
    INVALID_INPUT,
    NOT_FOUND,
    UNAUTHORIZED,
    StandardPagination,
    filter_by_date,
    read_filters,
)
from apps.clinics.models import Department
from apps.doctors import services
from apps.doctors.models import AvailabilitySlot
from apps.doctors.serializers import (
    AvailabilityFilterSerializer,
    AvailableSlotSerializer,
    BulkSlotResultSerializer,
    BulkSlotSerializer,
    DoctorFilterSerializer,
    DoctorSerializer,
    ManagedSlotFilterSerializer,
    ManagedSlotSerializer,
    SlotInputSerializer,
)

DISCOVERY_TAGS = ["discovery"]


class DoctorQuerysetMixin:
    serializer_class = DoctorSerializer

    def get_queryset(self):
        return (
            services.active_doctors()
            .select_related("user", "department__clinic")
            .order_by("user__first_name", "user__last_name", "pk")
        )


@extend_schema(
    tags=DISCOVERY_TAGS,
    summary="List and filter doctors",
    parameters=[DoctorFilterSerializer],
    responses={
        200: DoctorSerializer(many=True),
        400: INVALID_INPUT,
        401: UNAUTHORIZED,
    },
)
class DoctorListView(DoctorQuerysetMixin, generics.ListAPIView):
    pagination_class = StandardPagination

    def get_queryset(self):
        doctors = super().get_queryset()
        filters = read_filters(DoctorFilterSerializer, self.request)
        if "clinic" in filters:
            doctors = doctors.filter(department__clinic=filters["clinic"])
        if "department" in filters:
            doctors = doctors.filter(department=filters["department"])
        if "specialization" in filters:
            doctors = doctors.filter(specialization__iexact=filters["specialization"])
        if "is_available" in filters:
            doctors = doctors.filter(is_available=filters["is_available"])
        for word in filters.get("search", "").split():
            doctors = doctors.filter(
                Q(user__first_name__icontains=word) | Q(user__last_name__icontains=word)
            )
        return doctors


@extend_schema(
    tags=DISCOVERY_TAGS,
    summary="Get a doctor",
    responses={200: DoctorSerializer, 401: UNAUTHORIZED, 404: NOT_FOUND},
)
class DoctorDetailView(DoctorQuerysetMixin, generics.RetrieveAPIView):
    pass


@extend_schema(
    tags=DISCOVERY_TAGS,
    summary="List a department's doctors",
    responses={200: DoctorSerializer(many=True), 401: UNAUTHORIZED, 404: NOT_FOUND},
)
class DepartmentDoctorsView(DoctorQuerysetMixin, generics.ListAPIView):
    pagination_class = StandardPagination

    def get_queryset(self):
        department = get_object_or_404(
            Department, pk=self.kwargs["pk"], is_active=True, clinic__is_active=True
        )
        return super().get_queryset().filter(department=department)


@extend_schema(
    tags=DISCOVERY_TAGS,
    summary="List a doctor's free slots",
    description=(
        "Future, active and unbooked slots. Returns 7 days from today unless "
        "dates are given, and at most 31 days. Set both dates to the same day for "
        "one day. Empty if the doctor is not accepting bookings."
    ),
    parameters=[AvailabilityFilterSerializer],
    responses={
        200: AvailableSlotSerializer(many=True),
        400: INVALID_INPUT,
        401: UNAUTHORIZED,
        404: NOT_FOUND,
    },
)
class DoctorAvailabilityView(generics.ListAPIView):
    serializer_class = AvailableSlotSerializer
    # The date range limits the number of results.
    pagination_class = None

    def get_queryset(self):
        filters = read_filters(AvailabilityFilterSerializer, self.request)
        doctor = get_object_or_404(services.active_doctors(), pk=self.kwargs["pk"])
        slots = services.available_slots().filter(doctor=doctor)
        return filter_by_date(slots, "start_time", **filters)


SLOT_RESPONSES = {
    400: INVALID_INPUT,
    401: UNAUTHORIZED,
    403: FORBIDDEN,
    404: NOT_FOUND,
    409: CONFLICT,
}
CREATE_RESPONSES = {
    code: response for code, response in SLOT_RESPONSES.items() if code != 404
}
ACTION_RESPONSES = {
    code: response for code, response in SLOT_RESPONSES.items() if code != 400
}


@extend_schema_view(
    list=extend_schema(
        summary="List your own slots",
        description="Starts from today unless a date is given.",
        parameters=[ManagedSlotFilterSerializer],
        responses={
            200: ManagedSlotSerializer(many=True),
            400: INVALID_INPUT,
            401: UNAUTHORIZED,
            403: FORBIDDEN,
        },
    ),
)
@extend_schema(tags=["availability"])
class AvailabilitySlotViewSet(viewsets.GenericViewSet):
    """Slots of the logged-in doctor. The doctor is never read from the request."""

    queryset = AvailabilitySlot.objects.none()
    lookup_value_converter = "uuid"
    permission_classes = [IsDoctor, IsInUserScope]
    serializer_class = ManagedSlotSerializer
    pagination_class = StandardPagination

    def get_queryset(self):
        return managed_slots_for(self.request.user).annotate(
            is_booked=services.is_occupied()
        )

    def slot_response(self, slot, status_code=status.HTTP_200_OK):
        slot = self.get_queryset().get(pk=slot.pk)
        return Response(ManagedSlotSerializer(slot).data, status=status_code)

    def list(self, request):
        filters = read_filters(ManagedSlotFilterSerializer, request)
        if "date_from" not in filters and "date_to" not in filters:
            filters["date_from"] = timezone.localdate()
        slots = filter_by_date(
            self.get_queryset(),
            "start_time",
            filters.pop("date_from", None),
            filters.pop("date_to", None),
        ).filter(**filters)
        page = self.paginate_queryset(slots.order_by("start_time", "pk"))
        return self.get_paginated_response(ManagedSlotSerializer(page, many=True).data)

    @extend_schema(
        summary="Create a slot",
        request=SlotInputSerializer,
        responses={201: ManagedSlotSerializer, **CREATE_RESPONSES},
        examples=[
            OpenApiExample(
                "One slot",
                request_only=True,
                value={
                    "start_time": "2026-12-21T09:00:00+05:30",
                    "end_time": "2026-12-21T09:30:00+05:30",
                },
            )
        ],
    )
    def create(self, request):
        serializer = SlotInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        times = serializer.validated_data
        [slot] = services.create_slots(
            request.user, [(times["start_time"], times["end_time"])]
        )
        return self.slot_response(slot, status.HTTP_201_CREATED)

    @extend_schema(
        summary="Create slots for a date range",
        description=(
            "Creates every slot or none. Any overlap or duplicate returns 409 "
            "with the conflicting slots, and any past slot returns 400."
        ),
        request=BulkSlotSerializer,
        responses={
            201: OpenApiResponse(BulkSlotResultSerializer),
            **CREATE_RESPONSES,
        },
        examples=[
            OpenApiExample(
                "A working week",
                request_only=True,
                value={
                    "start_date": "2026-12-28",
                    "end_date": "2027-01-02",
                    "sessions": [
                        {"start_time": "09:00", "end_time": "12:00"},
                        {"start_time": "14:00", "end_time": "17:00"},
                    ],
                    "slot_duration_minutes": 30,
                    "weekdays": ["MON", "TUE", "WED", "THU", "FRI"],
                },
            )
        ],
    )
    @action(detail=False, methods=["post"])
    def bulk(self, request):
        serializer = BulkSlotSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        times = services.build_slot_times(**serializer.validated_data)
        slots = services.create_slots(request.user, times)
        result = BulkSlotResultSerializer({"created": len(slots), "slots": slots})
        return Response(result.data, status=status.HTTP_201_CREATED)

    @extend_schema(
        summary="Change a slot's times",
        description="Only for active future slots that were never booked.",
        request=SlotInputSerializer,
        responses={200: ManagedSlotSerializer, **SLOT_RESPONSES},
    )
    def partial_update(self, request, pk):
        serializer = SlotInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        return self.slot_response(
            services.update_slot(request.user, pk, **serializer.validated_data)
        )

    @extend_schema(
        summary="Deactivate a slot",
        description="Only for future slots without an active booking.",
        request=None,
        responses={200: ManagedSlotSerializer, **ACTION_RESPONSES},
    )
    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk):
        return self.slot_response(services.set_slot_active(request.user, pk, False))

    @extend_schema(
        summary="Reactivate a slot",
        description="Only for future slots that do not overlap an active slot.",
        request=None,
        responses={200: ManagedSlotSerializer, **ACTION_RESPONSES},
    )
    @action(detail=True, methods=["post"])
    def reactivate(self, request, pk):
        return self.slot_response(services.set_slot_active(request.user, pk, True))
