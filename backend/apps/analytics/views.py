from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin, IsDoctor
from apps.analytics import metrics
from apps.analytics.serializers import (
    AdminAnalyticsSerializer,
    AdminFilterSerializer,
    DoctorAnalyticsSerializer,
    PeriodSerializer,
)
from apps.api import FORBIDDEN, INVALID_INPUT, UNAUTHORIZED, read_filters
from apps.doctors.models import Doctor

ERRORS = {400: INVALID_INPUT, 401: UNAUTHORIZED, 403: FORBIDDEN}


@extend_schema(tags=["analytics"])
class AdminAnalyticsView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        summary="Statistics for all clinics",
        description="Totals only, without patients or clinical data.",
        parameters=[AdminFilterSerializer],
        responses={200: AdminAnalyticsSerializer, **ERRORS},
    )
    def get(self, request):
        scope = metrics.Scope(**read_filters(AdminFilterSerializer, request))
        return Response({**metrics.overview(scope), **metrics.breakdowns(scope)})


@extend_schema(tags=["analytics"])
class DoctorAnalyticsView(APIView):
    permission_classes = [IsDoctor]

    @extend_schema(
        summary="Statistics for your own visits",
        description="Only the dates can be chosen. Other filters are ignored.",
        parameters=[PeriodSerializer],
        responses={200: DoctorAnalyticsSerializer, **ERRORS},
    )
    def get(self, request):
        period = read_filters(PeriodSerializer, request)
        # A missing profile must not become an unfiltered scope.
        doctor = get_object_or_404(Doctor, user=request.user)
        return Response(metrics.overview(metrics.Scope(**period, doctor=doctor.pk)))
