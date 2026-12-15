from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics

from apps.api import NOT_FOUND, UNAUTHORIZED, StandardPagination
from apps.clinics.models import Clinic, Department
from apps.clinics.serializers import ClinicSerializer, DepartmentSerializer

TAGS = ["discovery"]


@extend_schema(
    tags=TAGS,
    summary="List active clinics",
    responses={200: ClinicSerializer(many=True), 401: UNAUTHORIZED},
)
class ClinicListView(generics.ListAPIView):
    queryset = Clinic.objects.filter(is_active=True)
    serializer_class = ClinicSerializer
    pagination_class = StandardPagination


@extend_schema(
    tags=TAGS,
    summary="Get an active clinic",
    responses={200: ClinicSerializer, 401: UNAUTHORIZED, 404: NOT_FOUND},
)
class ClinicDetailView(generics.RetrieveAPIView):
    queryset = Clinic.objects.filter(is_active=True)
    serializer_class = ClinicSerializer


@extend_schema(
    tags=TAGS,
    summary="List a clinic's active departments",
    responses={
        200: DepartmentSerializer(many=True),
        401: UNAUTHORIZED,
        404: NOT_FOUND,
    },
)
class ClinicDepartmentsView(generics.ListAPIView):
    queryset = Department.objects.filter(is_active=True)
    serializer_class = DepartmentSerializer
    pagination_class = StandardPagination

    def get_queryset(self):
        clinic = get_object_or_404(Clinic, pk=self.kwargs["pk"], is_active=True)
        return super().get_queryset().filter(clinic=clinic)
