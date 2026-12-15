from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.authorization import ai_summaries_for, medical_records_for
from apps.accounts.permissions import ActionPermissionsMixin, IsDoctor
from apps.ai_assistant import services
from apps.ai_assistant.models import AISummary
from apps.ai_assistant.serializers import (
    AISummarySerializer,
    AISummaryUpdateSerializer,
)
from apps.ai_assistant.summary import fingerprint
from apps.api import (
    CONFLICT,
    FORBIDDEN,
    INVALID_INPUT,
    NOT_FOUND,
    UNAUTHORIZED,
    StandardPagination,
)

ERRORS = {401: UNAUTHORIZED, 403: FORBIDDEN, 404: NOT_FOUND}
DRAFT_ONLY = (
    "Only the newest generated draft, and only while the record is unchanged."
)


class SummaryViewSet(ActionPermissionsMixin, viewsets.GenericViewSet):
    queryset = AISummary.objects.none()
    serializer_class = AISummarySerializer

    def get_queryset(self):
        return ai_summaries_for(self.request.user)

    def represent(self, record, summaries, many=False):
        context = {
            "fingerprint": fingerprint(record),
            "newest_id": services.newest_summary_id(record.pk),
        }
        return AISummarySerializer(summaries, many=many, context=context).data


@extend_schema(tags=["AI summaries"])
class RecordSummaryViewSet(SummaryViewSet):
    """Summaries of one medical record."""

    pagination_class = StandardPagination
    permissions_by_action = {"list": [IsDoctor], "create": [IsDoctor]}

    def get_throttles(self):
        # Only generating is limited. Reading is not.
        self.throttle_scope = "generate_summary" if self.action == "create" else None
        return super().get_throttles()

    def get_record(self):
        return get_object_or_404(
            medical_records_for(self.request.user).select_related("appointment"),
            pk=self.kwargs["record_id"],
        )

    @extend_schema(
        summary="List a record's AI summaries, newest first",
        responses={200: AISummarySerializer(many=True), **ERRORS},
    )
    def list(self, request, record_id):
        record = self.get_record()
        page = self.paginate_queryset(
            self.get_queryset()
            .filter(medical_record=record)
            .order_by("-created_at", "pk")
        )
        return self.get_paginated_response(self.represent(record, page, many=True))

    @extend_schema(
        summary="Generate a summary",
        description=(
            "Starts the documentation agent in the background. Generating again "
            "adds a version and keeps the earlier ones."
        ),
        request=None,
        responses={
            202: AISummarySerializer,
            **ERRORS,
            409: CONFLICT,
            429: OpenApiResponse(description="Too many requests."),
            503: OpenApiResponse(description="The agent is turned off."),
        },
    )
    def create(self, request, record_id):
        summary = services.request_summary(request.user, record_id)
        return Response(
            self.represent(summary.medical_record, summary),
            status=status.HTTP_202_ACCEPTED,
        )


@extend_schema(tags=["AI summaries"])
class AISummaryViewSet(SummaryViewSet):
    lookup_value_converter = "uuid"
    permissions_by_action = {
        "retrieve": [IsDoctor],
        "partial_update": [IsDoctor],
        "approve": [IsDoctor],
        "reject": [IsDoctor],
    }

    def respond(self, summary):
        return Response(self.represent(summary.medical_record, summary))

    @extend_schema(
        summary="Get an AI summary", responses={200: AISummarySerializer, **ERRORS}
    )
    def retrieve(self, request, pk):
        return self.respond(self.get_object())

    @extend_schema(
        summary="Edit a draft",
        description=DRAFT_ONLY,
        request=AISummaryUpdateSerializer,
        responses={
            200: AISummarySerializer,
            400: INVALID_INPUT,
            **ERRORS,
            409: CONFLICT,
        },
    )
    def partial_update(self, request, pk):
        serializer = AISummaryUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        text = serializer.validated_data["summary_text"]
        return self.respond(services.edit_summary(request.user, pk, text))

    @extend_schema(
        summary="Approve a draft",
        description=f"{DRAFT_ONLY} It does not change the medical record.",
        request=None,
        responses={200: AISummarySerializer, **ERRORS, 409: CONFLICT},
    )
    @action(detail=True, methods=["post"])
    def approve(self, request, pk):
        return self.respond(services.approve_summary(request.user, pk))

    @extend_schema(
        summary="Reject a draft",
        request=None,
        responses={200: AISummarySerializer, **ERRORS, 409: CONFLICT},
    )
    @action(detail=True, methods=["post"])
    def reject(self, request, pk):
        return self.respond(services.reject_summary(request.user, pk))
