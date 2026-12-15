import os
import secrets
from datetime import datetime
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.accounts.models import User
from apps.clinics.models import Clinic, Department
from apps.doctors.models import AvailabilitySlot, Doctor

# Monday 00:00 in Asia/Kolkata, so the window holds six full working days.
MONDAY = datetime(2027, 1, 4, tzinfo=timezone.get_default_timezone())


@override_settings(
    DEBUG=True,
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class SeedInitialTests(TestCase):
    def seed(self):
        credentials = {
            "SEED_ADMIN_USERNAME": "seed_admin",
            "SEED_ADMIN_EMAIL": "admin@example.com",
            "SEED_ADMIN_PASSWORD": secrets.token_urlsafe(16),
            "SEED_STAFF_PASSWORD": secrets.token_urlsafe(16),
        }
        with (
            patch.dict(os.environ, credentials),
            patch("django.utils.timezone.now", return_value=MONDAY),
        ):
            call_command("seed_initial", stdout=StringIO())

    def count_records(self):
        return {
            "clinics": Clinic.objects.count(),
            "departments": Department.objects.count(),
            "doctors": Doctor.objects.count(),
            "users": User.objects.count(),
            "slots": AvailabilitySlot.objects.count(),
        }

    def test_repeated_seeding_creates_no_duplicates_and_keeps_passwords(self):
        self.seed()
        counts = self.count_records()
        passwords = dict(User.objects.values_list("username", "password"))

        # The second run has different passwords in the environment.
        self.seed()

        self.assertEqual(
            counts,
            {
                "clinics": 4,
                "departments": 12,
                "doctors": 24,
                "users": 29,
                "slots": 1728,
            },
        )
        self.assertEqual(self.count_records(), counts)
        self.assertEqual(
            dict(User.objects.values_list("username", "password")), passwords
        )
