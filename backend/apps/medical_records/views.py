from django.db.models import Prefetch
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiResponse,
    PolymorphicProxySerializer,
    extend_schema,
    extend_schema_view,
)
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.authorization import medical_records_for, prescriptions_for
from apps.accounts.models import User
from apps.accounts.permissions import ActionPermissionsMixin, IsDoctor, IsPatient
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
from apps.medical_records import services
from apps.medical_records.models import MedicalRecord, Prescription
from apps.medical_records.serializers import (
    DoctorMedicalRecordSerializer,
    MedicalRecordCreateSerializer,
    MedicalRecordFilterSerializer,
    MedicalRecordUpdateSerializer,
    PatientMedicalRecordSerializer,
    PrescriptionInputSerializer,
    PrescriptionSerializer,
)

RECORD = PolymorphicProxySerializer(
    component_name="MedicalRecordDetails",
    serializers=[PatientMedicalRecordSerializer, DoctorMedicalRecordSerializer],
    resource_type_field_name=None,
)
READ_ERRORS = {401: UNAUTHORIZED, 403: FORBIDDEN, 404: NOT_FOUND}
WRITE_ERRORS = {400: INVALID_INPUT, **READ_ERRORS, 409: CONFLICT}
IN_PROGRESS_ONLY = "Only the assigned doctor, while the consultation is in progress."
READ = [IsDoctor | IsPatient]
EXAMPLE_ID = "00000000-0000-0000-0000-000000000000"


def validated(serializer_class, request, partial=False):
    serializer = serializer_class(data=request.data, partial=partial)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


@extend_schema_view(
    list=extend_schema(
        summary="List medical records you can reach",
        description=(
            "Doctors see records from their own appointments. Patients see their "
            "own once the consultation is completed, without clinical notes."
        ),
        parameters=[MedicalRecordFilterSerializer],
        responses={
            200: RECORD,
            400: INVALID_INPUT,
            401: UNAUTHORIZED,
            403: FORBIDDEN,
        },
    ),
    retrieve=extend_schema(
        summary="Get a medical record", responses={200: RECORD, **READ_ERRORS}
    ),
)
@extend_schema(tags=["medical records"])
class MedicalRecordViewSet(ActionPermissionsMixin, viewsets.GenericViewSet):
    queryset = MedicalRecord.objects.none()
    serializer_class = PatientMedicalRecordSerializer
    pagination_class = StandardPagination
    lookup_value_converter = "uuid"
    permissions_by_action = {
        "list": READ,
        "retrieve": READ,
        "create": [IsDoctor],
        "partial_update": [IsDoctor],
        "prescriptions": READ,
        "add_prescription": [IsDoctor],
    }

    def get_queryset(self):
        return (
            medical_records_for(self.request.user)
            .select_related(
                "appointment__patient__user",
                "appointment__availability_slot__doctor__user",
                "appointment__availability_slot__doctor__department__clinic",
            )
            .prefetch_related(
                Prefetch(
                    "prescriptions",
                    queryset=Prescription.objects.order_by("created_at", "pk"),
                )
            )
            .order_by("-appointment__availability_slot__start_time", "pk")
        )

    def represent(self, record):
        if self.request.user.role == User.Role.DOCTOR:
            return DoctorMedicalRecordSerializer(record).data
        return PatientMedicalRecordSerializer(record).data

    def record_response(self, record, status_code=status.HTTP_200_OK):
        record = self.get_queryset().get(pk=record.pk)
        return Response(self.represent(record), status=status_code)

    def list(self, request):
        filters = read_filters(MedicalRecordFilterSerializer, request)
        records = filter_by_date(
            self.get_queryset(),
            "appointment__availability_slot__start_time",
            filters.get("date_from"),
            filters.get("date_to"),
        )
        if "appointment" in filters:
            records = records.filter(appointment=filters["appointment"])
        if "patient" in filters:
            records = records.filter(appointment__patient=filters["patient"])
        page = self.paginate_queryset(records)
        return self.get_paginated_response([self.represent(item) for item in page])

    def retrieve(self, request, pk):
        return Response(self.represent(self.get_object()))

    @extend_schema(
        summary="Create a medical record",
        description=f"{IN_PROGRESS_ONLY} One for each appointment.",
        request=MedicalRecordCreateSerializer,
        responses={201: DoctorMedicalRecordSerializer, **WRITE_ERRORS},
        examples=[
            OpenApiExample(
                "Medical record",
                request_only=True,
                value={
                    "appointment_id": EXAMPLE_ID,
                    "symptoms": "Example symptoms",
                    "clinical_notes": "Example internal notes",
                    "diagnosis": "Example diagnosis",
                    "treatment_plan": "Example treatment plan",
                    "follow_up_date": "2027-01-15",
                },
            )
        ],
    )
    def create(self, request):
        fields = validated(MedicalRecordCreateSerializer, request)
        record = services.create_record(
            request.user, fields.pop("appointment_id"), fields
        )
        return self.record_response(record, status.HTTP_201_CREATED)

    @extend_schema(
        summary="Change a medical record",
        description=IN_PROGRESS_ONLY,
        request=MedicalRecordUpdateSerializer,
        responses={200: DoctorMedicalRecordSerializer, **WRITE_ERRORS},
    )
    def partial_update(self, request, pk):
        fields = validated(MedicalRecordUpdateSerializer, request, partial=True)
        return self.record_response(services.update_record(request.user, pk, fields))

    @extend_schema(
        summary="List a record's prescriptions",
        responses={200: PrescriptionSerializer(many=True), **READ_ERRORS},
    )
    @action(detail=True, methods=["get"])
    def prescriptions(self, request, pk):
        record = self.get_object()
        page = self.paginate_queryset(
            prescriptions_for(request.user)
            .filter(medical_record=record)
            .order_by("created_at", "pk")
        )
        return self.get_paginated_response(PrescriptionSerializer(page, many=True).data)

    @extend_schema(
        summary="Add a prescription",
        description=IN_PROGRESS_ONLY,
        request=PrescriptionInputSerializer,
        responses={201: PrescriptionSerializer, **WRITE_ERRORS},
        examples=[
            OpenApiExample(
                "Prescription",
                request_only=True,
                value={
                    "medication_name": "Example Medication A",
                    "dosage": "Example dosage",
                    "frequency": "Example frequency",
                    "duration": "Example duration",
                    "instructions": "Example instructions",
                },
            )
        ],
    )
    @prescriptions.mapping.post
    def add_prescription(self, request, pk):
        prescription = services.add_prescription(
            request.user, pk, validated(PrescriptionInputSerializer, request)
        )
        return Response(
            PrescriptionSerializer(prescription).data, status=status.HTTP_201_CREATED
        )


@extend_schema(tags=["medical records"])
class PrescriptionViewSet(ActionPermissionsMixin, viewsets.GenericViewSet):
    queryset = Prescription.objects.none()
    serializer_class = PrescriptionSerializer
    lookup_value_converter = "uuid"
    permissions_by_action = {
        "retrieve": READ,
        "partial_update": [IsDoctor],
        "destroy": [IsDoctor],
    }

    def get_queryset(self):
        return prescriptions_for(self.request.user)

    @extend_schema(
        summary="Get a prescription",
        description="Patients can see it once the consultation is completed.",
        responses={200: PrescriptionSerializer, **READ_ERRORS},
    )
    def retrieve(self, request, pk):
        return Response(PrescriptionSerializer(self.get_object()).data)

    @extend_schema(
        summary="Change a prescription",
        description=IN_PROGRESS_ONLY,
        request=PrescriptionInputSerializer,
        responses={200: PrescriptionSerializer, **WRITE_ERRORS},
    )
    def partial_update(self, request, pk):
        fields = validated(PrescriptionInputSerializer, request, partial=True)
        prescription = services.update_prescription(request.user, pk, fields)
        return Response(PrescriptionSerializer(prescription).data)

    @extend_schema(
        summary="Remove a prescription added by mistake",
        description=IN_PROGRESS_ONLY,
        responses={
            204: OpenApiResponse(description="Removed."),
            **READ_ERRORS,
            409: CONFLICT,
        },
    )
    def destroy(self, request, pk):
        services.delete_prescription(request.user, pk)
        return Response(status=status.HTTP_204_NO_CONTENT)
