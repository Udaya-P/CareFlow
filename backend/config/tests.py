from unittest.mock import patch

from django.db import OperationalError
from django.test import TestCase
from django.urls import reverse


class HealthCheckTests(TestCase):
    def test_returns_200_when_database_is_available(self):
        response = self.client.get(reverse("health-check"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "status": "healthy",
                "service": "careflow-backend",
                "database": "connected",
            },
        )

    def test_returns_generic_503_when_database_is_unavailable(self):
        error = OperationalError("password authentication failed for secret_user")

        with (
            patch("config.views.connection.cursor", side_effect=error),
            self.assertLogs("config.views", level="ERROR"),
        ):
            response = self.client.get(reverse("health-check"))

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json(),
            {
                "status": "unhealthy",
                "service": "careflow-backend",
                "database": "unavailable",
            },
        )
