from django.utils import timezone
from drf_spectacular.utils import (
    PolymorphicProxySerializer,
    extend_schema,
    extend_schema_view,
)
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import User
from apps.accounts.permissions import (
    ActionPermissionsMixin,
    IsAdmin,
    IsDoctor,
    IsReceptionist,
)
from apps.api import (
    CONFLICT,
    FORBIDDEN,
    INVALID_INPUT,
    NOT_FOUND,
    UNAUTHORIZED,
    StandardPagination,
    read_filters,
)
from apps.appointments import queue_services
from apps.appointments.models import QueueEntry
from apps.appointments.queue_serializers import (
    CallNextSerializer,
    QueueEntrySerializer,
    QueueFilterSerializer,
    StaffQueueEntrySerializer,
)

ENTRY = PolymorphicProxySerializer(
    component_name="QueueEntryDetails",
    serializers=[QueueEntrySerializer, StaffQueueEntrySerializer],
    resource_type_field_name=None,
)
ACTION_RESPONSES = {
    200: StaffQueueEntrySerializer,
    401: UNAUTHORIZED,
    403: FORBIDDEN,
    404: NOT_FOUND,
    409: CONFLICT,
}
STAFF_ROLES = (User.Role.DOCTOR, User.Role.RECEPTIONIST, User.Role.ADMIN)
MANAGE_QUEUE = [IsDoctor | IsReceptionist | IsAdmin]


@extend_schema_view(
    list=extend_schema(
        summary="List queue entries you can reach",
        description=(
            "Patients see only their own entries, doctors their own queue, "
            "receptionists their clinic's and admins all. Shows today by default, "
            "in token order for each doctor."
        ),
        parameters=[QueueFilterSerializer],
        responses={200: ENTRY, 400: INVALID_INPUT, 401: UNAUTHORIZED},
    ),
    retrieve=extend_schema(
        summary="Get a queue entry",
        responses={200: ENTRY, 401: UNAUTHORIZED, 404: NOT_FOUND},
    ),
)
@extend_schema(tags=["queue"])
class QueueViewSet(ActionPermissionsMixin, viewsets.GenericViewSet):
    queryset = QueueEntry.objects.none()
    serializer_class = QueueEntrySerializer
    pagination_class = StandardPagination
    lookup_value_converter = "uuid"
    permissions_by_action = {
        "list": [IsAuthenticated],
        "retrieve": [IsAuthenticated],
        "call": MANAGE_QUEUE,
        "call_next": MANAGE_QUEUE,
        "skip": MANAGE_QUEUE,
        "rejoin": MANAGE_QUEUE,
        "start_consultation": [IsDoctor],
        "complete_consultation": [IsDoctor],
    }

    def get_queryset(self):
        return queue_services.queue_details(self.request.user)

    def represent(self, entry):
        if self.request.user.role in STAFF_ROLES:
            return StaffQueueEntrySerializer(entry).data
        return QueueEntrySerializer(entry).data

    def entry_response(self, entry):
        return Response(self.represent(self.get_queryset().get(pk=entry.pk)))

    def list(self, request):
        filters = read_filters(QueueFilterSerializer, request)
        entries = self.get_queryset().filter(
            queue_date=filters.get("date", timezone.localdate())
        )
        for name, lookup in {
            "doctor": "doctor",
            "clinic": "doctor__department__clinic",
            "department": "doctor__department",
            "status": "status",
        }.items():
            if name in filters:
                entries = entries.filter(**{lookup: filters[name]})
        page = self.paginate_queryset(entries)
        return self.get_paginated_response([self.represent(item) for item in page])

    def retrieve(self, request, pk):
        return Response(self.represent(self.get_object()))

    @extend_schema(
        summary="Call a chosen waiting patient",
        description="Refused while the doctor has another patient called or in "
        "consultation.",
        request=None,
        responses=ACTION_RESPONSES,
    )
    @action(detail=True, methods=["post"])
    def call(self, request, pk):
        return self.entry_response(queue_services.call(request.user, pk))

    @extend_schema(
        summary="Call the next waiting patient",
        description="Calls the lowest waiting token in today's queue. Returns 409 "
        "if nobody is waiting or the doctor already has a patient.",
        request=CallNextSerializer,
        responses={**ACTION_RESPONSES, 400: INVALID_INPUT},
    )
    @action(detail=False, methods=["post"], url_path="call-next")
    def call_next(self, request):
        serializer = CallNextSerializer(
            data=request.data, context=self.get_serializer_context()
        )
        serializer.is_valid(raise_exception=True)
        doctor_id = serializer.validated_data.get("doctor")
        return self.entry_response(queue_services.call_next(request.user, doctor_id))

    @extend_schema(
        summary="Skip a patient who is not present",
        description="The patient stays checked in and can rejoin the same day.",
        request=None,
        responses=ACTION_RESPONSES,
    )
    @action(detail=True, methods=["post"])
    def skip(self, request, pk):
        return self.entry_response(queue_services.skip(request.user, pk))

    @extend_schema(
        summary="Return a skipped patient to the queue",
        description="Keeps the original token, so the patient may be next.",
        request=None,
        responses=ACTION_RESPONSES,
    )
    @action(detail=True, methods=["post"])
    def rejoin(self, request, pk):
        return self.entry_response(queue_services.rejoin(request.user, pk))

    @extend_schema(
        summary="Start the consultation with a called patient",
        description="Only the assigned doctor.",
        request=None,
        responses=ACTION_RESPONSES,
    )
    @action(detail=True, methods=["post"], url_path="start-consultation")
    def start_consultation(self, request, pk):
        return self.entry_response(queue_services.start_consultation(request.user, pk))

    @extend_schema(
        summary="Complete a consultation",
        description="Only the assigned doctor. Needs a medical record, which can "
        "no longer be changed afterwards.",
        request=None,
        responses=ACTION_RESPONSES,
    )
    @action(detail=True, methods=["post"], url_path="complete-consultation")
    def complete_consultation(self, request, pk):
        return self.entry_response(
            queue_services.complete_consultation(request.user, pk)
        )
