from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch

from django.core import mail
from django.db import connection, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from apps.appointments.models import Appointment
from apps.appointments.services import book_appointment, cancel_appointment
from apps.appointments.tests import BookingTestMixin
from apps.notifications import email, reminders
from apps.notifications.models import Notification
from apps.notifications.tasks import send_notification_email
from apps.realtime.publisher import publisher


class EventPublicationTests(BookingTestMixin, TestCase):
    def test_events_follow_the_transaction(self):
        self.create_records()
        [patient] = self.create_patients(1)
        received = []
        publisher.subscribe(received.extend)
        self.addCleanup(publisher.unsubscribe, received.extend)

        # A rollback leaves no appointment, notification or event.
        with self.captureOnCommitCallbacks(execute=True):
            with self.assertRaises(RuntimeError), transaction.atomic():
                book_appointment(patient.user, self.create_slot("north").pk)
                raise RuntimeError
        self.assertEqual(received, [])
        self.assertFalse(Notification.objects.exists())

        # After a commit the booking succeeds even if Redis is unreachable.
        slot = self.create_slot("north")
        with (
            patch("apps.realtime.broadcast._send", side_effect=ConnectionError),
            patch(
                "apps.notifications.tasks.send_notification_email.apply_async",
                side_effect=ConnectionError,
            ),
            self.assertLogs("apps", level="ERROR"),
            self.captureOnCommitCallbacks(execute=True),
        ):
            response = self.book(patient, slot, reason="Private reason")
            self.assertEqual(received, [])
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            sorted(event.type for event in received),
            ["appointment.booked", "notification.created", "notification.created"],
        )
        for notification in Notification.objects.all():
            self.assertNotIn("Private", notification.title + notification.message)
        # The email is still marked as pending, so the next scan sends it.
        self.assertEqual(email.available().get().user, patient.user)


class ReminderTests(BookingTestMixin, TransactionTestCase):
    """Uses real threads, like several workers running the same scan."""

    def scan_together(self):
        def scan(_):
            try:
                return reminders.create_due()
            finally:
                connection.close()

        with ThreadPoolExecutor(4) as pool:
            return sum(pool.map(scan, range(4)))

    def create_visit(self, patient, hours, booked_days_ago=3, **fields):
        visit = Appointment.objects.create(
            patient=patient,
            availability_slot=self.create_slot("north", minutes=hours * 60),
            **fields,
        )
        booked_at = timezone.now() - timedelta(days=booked_days_ago)
        Appointment.objects.filter(pk=visit.pk).update(booked_at=booked_at)
        return visit

    def test_reminders_are_eligible_and_sent_once(self):
        self.create_records()
        self.start = timezone.now()
        patients = self.create_patients(9)
        for patient in patients:
            patient.user.email = f"{patient.user.username}@example.com"
            patient.user.save()
        tomorrow = self.create_visit(patients[0], 23)
        soon = self.create_visit(patients[1], 0.5, status="CONFIRMED")
        self.create_visit(patients[2], 30)
        self.create_visit(patients[3], 20, booked_days_ago=0)
        self.create_visit(patients[4], -2)
        now = timezone.now()
        self.create_visit(patients[5], 10, status="CANCELLED", cancelled_at=now)
        for n, status in enumerate(("CHECKED_IN", "COMPLETED", "NO_SHOW"), start=6):
            self.create_visit(patients[n], n, status=status)

        self.assertEqual(self.scan_together(), 2)
        self.assertEqual(self.scan_together(), 0)
        self.assertCountEqual(
            Notification.objects.values_list("event_key", flat=True),
            [f"reminder-24h:{tomorrow.pk}", f"reminder-1h:{soon.pk}"],
        )

        # One worker at a time can claim an email, until the claim is abandoned.
        reminder = Notification.objects.get(appointment=soon)
        claimed_at = email.claim(reminder.pk)
        self.assertIsNone(email.claim(reminder.pk))
        send_notification_email(str(reminder.pk))
        self.assertEqual(mail.outbox, [])
        Notification.objects.filter(pk=reminder.pk).update(
            email_claimed_at=claimed_at - email.CLAIM_TIMEOUT
        )
        for _ in range(2):
            send_notification_email(str(reminder.pk))
        self.assertEqual([message.to for message in mail.outbox], [[patients[1].user.email]])

        # A reminder for a visit cancelled meanwhile is not sent.
        cancel_appointment(patients[0].user, tomorrow.pk)
        for notification in Notification.objects.filter(
            user=patients[0].user, email_status="PENDING"
        ):
            send_notification_email(str(notification.pk))
        self.assertEqual(
            [message.subject for message in mail.outbox[1:]],
            ["CareFlow: Appointment cancelled"],
        )
