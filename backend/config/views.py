import logging

from django.db import Error, connection
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)

SERVICE_NAME = "careflow-backend"

health_response = inline_serializer(
    name="HealthCheck",
    fields={
        "status": serializers.CharField(),
        "service": serializers.CharField(),
        "database": serializers.CharField(),
    },
)


class HealthCheckView(APIView):
    # Session authentication queries the database, which would turn an outage
    # into a 500 before this view could report it.
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        summary="Check API and database health",
        responses={200: health_response, 503: health_response},
    )
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except Error:
            logger.exception("Health check could not reach the database")
            return Response(
                {
                    "status": "unhealthy",
                    "service": SERVICE_NAME,
                    "database": "unavailable",
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(
            {
                "status": "healthy",
                "service": SERVICE_NAME,
                "database": "connected",
            }
        )
