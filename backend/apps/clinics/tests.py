import os
import secrets
from collections import Counter
from datetime import datetime, timedelta
from io import StringIO
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.accounts.models import Patient, User
from apps.ai_assistant.models import AISummary
from apps.appointments.models import Appointment, QueueEntry
from apps.clinics.models import Clinic, Department
from apps.doctors.models import AvailabilitySlot, Doctor
from apps.medical_records.models import MedicalRecord, Prescription
from apps.notifications.models import Notification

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


@override_settings(
    DEBUG=True,
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class SeedDemoTests(TestCase):
    # Tuesday 11:10, during a clinic session, so live visits are created.
    now = MONDAY + timedelta(days=1, hours=11, minutes=10)
    models = [
        User,
        Patient,
        AvailabilitySlot,
        Appointment,
        QueueEntry,
        MedicalRecord,
        Prescription,
        AISummary,
        Notification,
    ]

    @classmethod
    def run_command(cls, *args, now):
        names = ["ADMIN_PASSWORD", "STAFF_PASSWORD", "PATIENT_PASSWORD"]
        variables = {f"SEED_{name}": secrets.token_urlsafe(16) for name in names}
        variables |= {
            "SEED_ADMIN_USERNAME": "seed_admin",
            "SEED_ADMIN_EMAIL": "admin@example.com",
            "SEED_DEMO_ENABLED": "True",
        }
        output = StringIO()
        with (
            patch.dict(os.environ, variables),
            patch("django.utils.timezone.now", return_value=now),
        ):
            try:
                call_command(*args, stdout=output)
            finally:
                cls.output = output.getvalue()

    @classmethod
    def setUpTestData(cls):
        cls.run_command("seed_initial", "--days=14", now=MONDAY)
        cls.run_command("seed_demo", now=cls.now)

    def snapshot(self):
        return {m.__name__: list(m.objects.order_by("pk").values()) for m in self.models}

    def test_rerun_changes_nothing_and_reports_missing_records(self):
        before = self.snapshot()
        self.run_command("seed_demo", now=self.now + timedelta(days=3))
        self.assertEqual(self.snapshot(), before)

        Prescription.objects.first().delete()
        before = self.snapshot()
        with self.assertRaisesMessage(CommandError, "incomplete"):
            self.run_command("seed_demo", now=self.now)
        self.assertIn("79 of 80  missing prescription:", self.output)
        self.assertEqual(self.snapshot(), before)

    def test_statuses_relationships_and_timestamps_are_consistent(self):
        appointments = Appointment.objects.select_related(
            "availability_slot", "queue_entry", "patient"
        )
        self.assertEqual(
            Counter(appointments.values_list("status", flat=True)),
            {
                "COMPLETED": 60,
                "BOOKED": 30,
                "CONFIRMED": 25,
                "CANCELLED": 15,
                "NO_SHOW": 10,
                "CHECKED_IN": 6,
                "IN_PROGRESS": 4,
            },
        )
        queue_statuses = {
            "COMPLETED": {"COMPLETED"},
            "IN_PROGRESS": {"IN_CONSULTATION"},
            "CHECKED_IN": {"WAITING", "CALLED"},
            "NO_SHOW": {"SKIPPED", None},
        }
        visits = set()
        for appointment in appointments:
            slot = appointment.availability_slot
            entry = getattr(appointment, "queue_entry", None)
            with self.subTest(status=appointment.status, start=slot.start_time):
                self.assertIn(
                    entry and entry.status,
                    queue_statuses.get(appointment.status, {None}),
                )
                self.assertLess(appointment.booked_at, slot.start_time)
                self.assertLessEqual(appointment.booked_at, appointment.updated_at)
                self.assertLessEqual(appointment.updated_at, self.now)
                if appointment.status in ("BOOKED", "CONFIRMED"):
                    self.assertGreater(slot.start_time, self.now)
                if appointment.status in ("COMPLETED", "NO_SHOW"):
                    self.assertLessEqual(slot.end_time, self.now)
                if appointment.status in ("CHECKED_IN", "IN_PROGRESS"):
                    self.assertTrue(slot.start_time <= self.now < slot.end_time)
                if appointment.cancelled_at:
                    self.assertLess(appointment.booked_at, appointment.cancelled_at)
                if entry:
                    self.assertEqual(entry.doctor_id, slot.doctor_id)
                    self.assertEqual(
                        entry.queue_date, timezone.localdate(slot.start_time)
                    )
                # One visit per patient per day also rules out overlaps.
                visit = (appointment.patient_id, timezone.localdate(slot.start_time))
                self.assertNotIn(visit, visits)
                visits.add(visit)

        for record in MedicalRecord.objects.select_related("appointment"):
            self.assertEqual(record.appointment.status, "COMPLETED")
        for summary in AISummary.objects.exclude(reviewed_by=None):
            self.assertEqual(
                summary.reviewed_by_id,
                summary.medical_record.appointment.availability_slot.doctor_id,
            )
            self.assertLessEqual(summary.created_at, summary.reviewed_at)
        for notification in Notification.objects.select_related("appointment__patient"):
            self.assertLessEqual(notification.read_at or self.now, self.now)
            self.assertLessEqual(notification.created_at, self.now)
            if notification.appointment:
                self.assertEqual(
                    notification.user_id, notification.appointment.patient.user_id
                )
