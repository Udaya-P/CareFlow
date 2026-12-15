from drf_spectacular.utils import (
    OpenApiExample,
    PolymorphicProxySerializer,
    extend_schema,
    extend_schema_view,
    inline_serializer,
)
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.authorization import appointments_for
from apps.accounts.permissions import (
    IsAdmin,
    IsInUserScope,
    IsPatient,
    IsReceptionist,
)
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
from apps.appointments import services
from apps.appointments.models import Appointment
from apps.appointments.serializers import (
    SERIALIZER_FOR_ROLE,
    AppointmentFilterSerializer,
    AppointmentSerializer,
    BookingSerializer,
    CancelSerializer,
    DoctorAppointmentSerializer,
    PatientAppointmentSerializer,
    RescheduleSerializer,
    StaffAppointmentSerializer,
)

APPOINTMENT = PolymorphicProxySerializer(
    component_name="Appointment",
    serializers=[
        PatientAppointmentSerializer,
        DoctorAppointmentSerializer,
        StaffAppointmentSerializer,
    ],
    resource_type_field_name=None,
)
RESCHEDULED = inline_serializer(
    "RescheduleResult",
    {
        "original_appointment_id": serializers.UUIDField(),
        "replacement_appointment_id": serializers.UUIDField(),
        "appointment": APPOINTMENT,
    },
)
WRITE_ERRORS = {
    400: INVALID_INPUT,
    401: UNAUTHORIZED,
    403: FORBIDDEN,
    404: NOT_FOUND,
    409: CONFLICT,
}
EXAMPLE_ID = "00000000-0000-0000-0000-000000000000"


@extend_schema_view(
    list=extend_schema(
        summary="List the appointments you can reach",
        description=(
            "Patients see their own, doctors their assigned, receptionists their "
            "clinic's and admins all. Filters only narrow that list. Only patients "
            "and doctors receive the visit and cancellation reasons."
        ),
        parameters=[AppointmentFilterSerializer],
        responses={200: APPOINTMENT, 400: INVALID_INPUT, 401: UNAUTHORIZED},
    ),
    retrieve=extend_schema(
        summary="Get an appointment",
        responses={200: APPOINTMENT, 401: UNAUTHORIZED, 404: NOT_FOUND},
    ),
)
@extend_schema(tags=["appointments"])
class AppointmentViewSet(viewsets.GenericViewSet):
    queryset = Appointment.objects.none()
    serializer_class = AppointmentSerializer
    pagination_class = StandardPagination
    lookup_value_converter = "uuid"
    # Role rules. Every action also requires IsInUserScope.
    permissions_by_action = {
        "list": [IsAuthenticated],
        "retrieve": [IsAuthenticated],
        "create": [IsPatient],
        "confirm": [IsReceptionist | IsAdmin],
        "cancel": [IsPatient | IsReceptionist | IsAdmin],
        "reschedule": [IsPatient | IsReceptionist | IsAdmin],
    }

    def get_permissions(self):
        classes = self.permissions_by_action.get(self.action, [IsInUserScope])
        return [permission() for permission in [*classes, IsInUserScope]]

    def get_queryset(self):
        return (
            appointments_for(self.request.user)
            .select_related(
                "patient__user",
                "availability_slot__doctor__user",
                "availability_slot__doctor__department__clinic",
            )
            .order_by("-availability_slot__start_time", "pk")
        )

    def represent(self, appointment):
        serializer_class = SERIALIZER_FOR_ROLE.get(
            self.request.user.role, AppointmentSerializer
        )
        return serializer_class(appointment).data

    def appointment_data(self, appointment):
        return self.represent(self.get_queryset().get(pk=appointment.pk))

    def read_input(self, serializer_class):
        serializer = serializer_class(
            data=self.request.data, context=self.get_serializer_context()
        )
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def list(self, request):
        filters = read_filters(AppointmentFilterSerializer, request)
        appointments = filter_by_date(
            self.get_queryset(),
            "availability_slot__start_time",
            filters.get("date_from"),
            filters.get("date_to"),
        )
        if "status" in filters:
            appointments = appointments.filter(status=filters["status"])
        if "clinic" in filters:
            appointments = appointments.filter(
                availability_slot__doctor__department__clinic=filters["clinic"]
            )
        if "doctor" in filters:
            appointments = appointments.filter(
                availability_slot__doctor=filters["doctor"]
            )
        page = self.paginate_queryset(appointments)
        return self.get_paginated_response([self.represent(item) for item in page])

    def retrieve(self, request, pk):
        return Response(self.represent(self.get_object()))

    @extend_schema(
        summary="Book an appointment",
        description=(
            "Patients only. The patient, doctor and clinic come from your account "
            "and the slot. Returns 409 if the slot is taken or you already have an "
            "appointment at that time."
        ),
        request=BookingSerializer,
        responses={201: PatientAppointmentSerializer, **WRITE_ERRORS},
        examples=[
            OpenApiExample(
                "Booking",
                request_only=True,
                value={"slot_id": EXAMPLE_ID, "reason": "Follow-up consultation"},
            )
        ],
    )
    def create(self, request):
        data = self.read_input(BookingSerializer)
        appointment = services.book_appointment(
            request.user, data["slot_id"], data["reason"]
        )
        return Response(
            self.appointment_data(appointment), status=status.HTTP_201_CREATED
        )

    @extend_schema(
        summary="Confirm a booked appointment",
        description="Receptionists and admins. Confirming again changes nothing.",
        request=None,
        responses={
            200: StaffAppointmentSerializer,
            401: UNAUTHORIZED,
            403: FORBIDDEN,
            404: NOT_FOUND,
            409: CONFLICT,
        },
    )
    @action(detail=True, methods=["post"])
    def confirm(self, request, pk):
        return Response(
            self.appointment_data(services.confirm_appointment(request.user, pk))
        )

    @extend_schema(
        summary="Cancel an appointment",
        description=(
            "Only booked or confirmed appointments that have not started. The "
            "slot becomes free again."
        ),
        request=CancelSerializer,
        responses={200: APPOINTMENT, **WRITE_ERRORS},
        examples=[
            OpenApiExample(
                "Cancellation",
                request_only=True,
                value={"reason": "I am travelling that day"},
            )
        ],
    )
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk):
        data = self.read_input(CancelSerializer)
        return Response(
            self.appointment_data(
                services.cancel_appointment(request.user, pk, data["reason"])
            )
        )

    @extend_schema(
        summary="Move an appointment to another slot with the same doctor",
        description=(
            "Cancels the original and books a replacement, which needs "
            "confirming again. If the new slot is unavailable, nothing changes."
        ),
        request=RescheduleSerializer,
        responses={201: RESCHEDULED, **WRITE_ERRORS},
        examples=[
            OpenApiExample(
                "Rescheduling",
                request_only=True,
                value={
                    "new_slot_id": EXAMPLE_ID,
                    "reason": "Requested a different appointment time",
                },
            )
        ],
    )
    @action(detail=True, methods=["post"])
    def reschedule(self, request, pk):
        data = self.read_input(RescheduleSerializer)
        original, replacement = services.reschedule_appointment(
            request.user, pk, data["new_slot_id"], data["reason"]
        )
        return Response(
            {
                "original_appointment_id": original.pk,
                "replacement_appointment_id": replacement.pk,
                "appointment": self.appointment_data(replacement),
            },
            status=status.HTTP_201_CREATED,
        )
