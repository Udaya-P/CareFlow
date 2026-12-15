from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Patient, User
from apps.appointments.models import Appointment
from apps.clinics.models import Clinic, Department
from apps.doctors.models import AvailabilitySlot, Doctor


class SchedulingConstraintTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        clinic = Clinic.objects.create(name="Test Clinic", branch_code="TEST")
        department = Department.objects.create(clinic=clinic, name="General Medicine")
        cls.doctor = Doctor.objects.create(
            user=User.objects.create_user("doctor", role=User.Role.DOCTOR),
            department=department,
            registration_number="TEST-001",
            consultation_fee=500,
        )
        cls.first_patient = Patient.objects.create(
            user=User.objects.create_user("first_patient")
        )
        cls.second_patient = Patient.objects.create(
            user=User.objects.create_user("second_patient")
        )
        cls.start = timezone.now() + timedelta(days=1)
        cls.slot = AvailabilitySlot.objects.create(
            doctor=cls.doctor,
            start_time=cls.start,
            end_time=cls.start + timedelta(minutes=30),
        )

    def book(self, patient):
        return Appointment.objects.create(patient=patient, availability_slot=self.slot)

    def test_slot_cannot_have_two_unreleased_appointments(self):
        self.book(self.first_patient)

        with (
            self.assertRaisesMessage(
                IntegrityError, "appointment_one_booking_per_slot"
            ),
            transaction.atomic(),
        ):
            self.book(self.second_patient)

    def test_cancelled_appointment_is_kept_and_releases_its_slot(self):
        cancelled = self.book(self.first_patient)
        cancelled.status = Appointment.Status.CANCELLED
        cancelled.cancelled_at = timezone.now()
        cancelled.save()

        rebooked = self.book(self.second_patient)

        self.assertCountEqual(self.slot.appointments.all(), [cancelled, rebooked])

    def test_active_slots_for_a_doctor_cannot_overlap(self):
        with (
            self.assertRaisesMessage(IntegrityError, "slot_no_overlap_per_doctor"),
            transaction.atomic(),
        ):
            AvailabilitySlot.objects.create(
                doctor=self.doctor,
                start_time=self.start + timedelta(minutes=15),
                end_time=self.start + timedelta(minutes=45),
            )

        # A slot that starts exactly when another ends is allowed.
        AvailabilitySlot.objects.create(
            doctor=self.doctor,
            start_time=self.start + timedelta(minutes=30),
            end_time=self.start + timedelta(minutes=60),
        )


class BookingTestMixin:
    """Two clinics with one doctor and one receptionist each."""

    def create_records(self):
        self.start = timezone.now() + timedelta(days=1)
        self.doctors = {}
        self.receptionists = {}
        for name in ("north", "south"):
            clinic = Clinic.objects.create(name=name, branch_code=name)
            self.doctors[name] = Doctor.objects.create(
                user=User.objects.create_user(f"doctor_{name}", role="DOCTOR"),
                department=Department.objects.create(clinic=clinic, name="General"),
                registration_number=name,
                consultation_fee=500,
            )
            self.receptionists[name] = User.objects.create_user(
                f"reception_{name}", role="RECEPTIONIST", clinic=clinic
            )

    def create_patients(self, count):
        return [
            Patient.objects.create(
                user=User.objects.create_user(f"patient_{n}", phone_number="9000000001")
            )
            for n in range(count)
        ]

    def create_slot(self, doctor, minutes=0):
        start = self.start + timedelta(minutes=minutes)
        return AvailabilitySlot.objects.create(
            doctor=self.doctors[doctor],
            start_time=start,
            end_time=start + timedelta(minutes=30),
        )

    def post(self, user, name, data=None, pk=None):
        client = APIClient()
        client.force_authenticate(user)
        url = reverse(f"appointment-{name}", args=[pk] if pk else None)
        return client.post(url, data or {}, format="json")

    def book(self, patient, slot, **extra):
        return self.post(patient.user, "list", {"slot_id": str(slot.pk), **extra})


class AppointmentWorkflowTests(BookingTestMixin, TestCase):
    def check(self, response, status):
        self.assertEqual(response.status_code, status, response.data)
        return response.data

    def test_booking_access_and_status_changes(self):
        self.create_records()
        first, second = self.create_patients(2)
        admin = User.objects.create_user("admin", role="ADMIN")
        doctor = self.doctors["north"].user
        north, south = self.receptionists["north"], self.receptionists["south"]
        slot = self.create_slot("north")
        later = self.create_slot("north", minutes=60)
        overlapping = self.create_slot("south", minutes=15)
        started = self.create_slot("north", minutes=-2 * 24 * 60)
        inactive = self.create_slot("north", minutes=120)
        AvailabilitySlot.objects.filter(pk=inactive.pk).update(is_active=False)

        # Booking.
        booking = {"slot_id": str(slot.pk)}
        self.check(APIClient().post(reverse("appointment-list"), booking), 401)
        for user in (doctor, north, admin):
            self.check(self.post(user, "list", booking), 403)
        without_profile = User.objects.create_user("no_profile")
        self.check(self.post(without_profile, "list", booking), 403)
        for field in ("patient", "doctor", "clinic", "status", "booked_at"):
            with self.subTest(field=field):
                data = booking | {field: str(second.pk)}
                self.check(self.post(first.user, "list", data), 400)
        self.check(self.book(first, started), 400)
        self.check(self.book(first, inactive), 404)
        Doctor.objects.update(is_available=False)
        self.check(self.book(first, slot), 404)
        Doctor.objects.update(is_available=True)

        created = self.check(self.book(first, slot, reason="Private reason"), 201)
        self.assertEqual(created["status"], "BOOKED")
        appointment = Appointment.objects.get()
        self.assertEqual(appointment.patient, first)
        self.check(self.book(second, slot), 409)
        self.check(self.book(first, overlapping), 409)
        self.assertEqual(Appointment.objects.count(), 1)

        # Who can see it, and which fields they receive.
        client = APIClient()
        detail = reverse("appointment-detail", args=[appointment.pk])
        for user, visible, sees_reason, patient_fields in (
            (first.user, True, True, None),
            (doctor, True, True, {"id", "name"}),
            (north, True, False, {"id", "name", "phone_number"}),
            (admin, True, False, {"id", "name", "phone_number"}),
            (second.user, False, None, None),
            (self.doctors["south"].user, False, None, None),
            (south, False, None, None),
        ):
            with self.subTest(viewer=user.username):
                client.force_authenticate(user)
                # Asking for another clinic's data must not widen the results.
                found = client.get(
                    reverse("appointment-list"),
                    {"clinic": str(self.doctors["north"].department.clinic_id)},
                ).data["results"]
                self.assertEqual(len(found), int(visible))
                data = self.check(client.get(detail), 200 if visible else 404)
                if visible:
                    for item in (data, found[0]):
                        self.assertEqual("reason_for_visit" in item, sees_reason)
                        self.assertEqual("cancellation_reason" in item, sees_reason)
                        patient = item.get("patient")
                        self.assertEqual(patient and set(patient), patient_fields)
        client.force_authenticate(first.user)
        self.check(client.patch(detail, {"status": "COMPLETED"}), 405)

        # Confirming.
        for user, status in (
            (first.user, 403),
            (doctor, 403),
            (south, 404),
            (north, 200),
            (admin, 200),  # Repeating it changes nothing.
        ):
            with self.subTest(confirmed_by=user.username):
                self.check(self.post(user, "confirm", pk=appointment.pk), status)
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, "CONFIRMED")

        # A failed reschedule leaves the original exactly as it was.
        def reschedule(user, new_slot, **data):
            data["new_slot_id"] = str(new_slot.pk)
            return self.post(user, "reschedule", data, pk=appointment.pk)

        taken = self.check(self.book(second, later), 201)
        before = Appointment.objects.filter(pk=appointment.pk).values().get()
        for user, new_slot, status in (
            (second.user, later, 404),
            (doctor, later, 403),
            (north, later, 400),  # Staff must give a reason.
            (first.user, slot, 400),
            (first.user, overlapping, 400),  # Another doctor.
            (first.user, inactive, 404),
            (first.user, later, 409),
        ):
            with self.subTest(rescheduled_by=user.username, expected=status):
                self.check(reschedule(user, new_slot), status)
                after = Appointment.objects.filter(pk=appointment.pk).values().get()
                self.assertEqual(after, before)
        self.assertEqual(Appointment.objects.count(), 2)

        # Cancelling releases the slot.
        def cancel(user, pk, **data):
            return self.post(user, "cancel", data, pk=pk)

        self.check(cancel(doctor, taken["id"], reason="x"), 403)
        self.check(cancel(south, taken["id"], reason="x"), 404)
        self.check(cancel(north, taken["id"]), 400)
        self.check(cancel(second.user, taken["id"]), 200)
        self.check(cancel(second.user, taken["id"]), 409)
        self.check(self.post(north, "confirm", pk=taken["id"]), 409)

        result = self.check(reschedule(north, later, reason="Doctor is away"), 201)
        appointment.refresh_from_db()
        replacement = Appointment.objects.get(pk=result["replacement_appointment_id"])
        self.assertEqual(result["original_appointment_id"], appointment.pk)
        self.assertEqual(appointment.status, "CANCELLED")
        self.assertEqual(appointment.cancellation_reason, "Rescheduled: Doctor is away")
        self.assertEqual(replacement.status, "BOOKED")
        self.assertEqual(replacement.patient, first)
        self.assertEqual(replacement.reason_for_visit, "Private reason")
        self.check(self.book(second, slot), 201)

        # Nothing changes after the start time, or from a later workflow's status.
        for status in ("CHECKED_IN", "IN_PROGRESS", "COMPLETED", "NO_SHOW"):
            Appointment.objects.filter(pk=replacement.pk).update(status=status)
            with self.subTest(status=status):
                self.check(cancel(first.user, replacement.pk), 409)
                self.check(self.post(north, "confirm", pk=replacement.pk), 409)
        past = Appointment.objects.create(patient=first, availability_slot=started)
        self.check(cancel(first.user, past.pk), 409)
        self.check(self.post(north, "confirm", pk=past.pk), 409)


class BookingConcurrencyTests(BookingTestMixin, TransactionTestCase):
    """Uses real threads, each with its own PostgreSQL connection."""

    def run_together(self, requests):
        barrier = Barrier(len(requests))

        def run(request):
            try:
                connection.ensure_connection()
                barrier.wait(timeout=10)
                return request().status_code
            finally:
                connection.close()

        with ThreadPoolExecutor(len(requests)) as pool:
            return sorted(pool.map(run, requests))

    def test_simultaneous_bookings_have_one_winner(self):
        self.create_records()
        patients = self.create_patients(8)
        slot = self.create_slot("north")

        with self.subTest("different patients, same slot"):
            statuses = self.run_together(
                [lambda p=patient: self.book(p, slot) for patient in patients]
            )
            self.assertEqual(statuses, [201] + [409] * 7)
            self.assertEqual(slot.appointments.count(), 1)

        # No constraint covers this case. It depends on the patient lock.
        for attempt in range(5):
            with self.subTest("one patient, overlapping slots", attempt=attempt):
                offset = 24 * 60 * (attempt + 1)
                slots = [
                    self.create_slot("north", offset),
                    self.create_slot("south", offset + 15),
                ]
                statuses = self.run_together(
                    [lambda s=slot: self.book(patients[0], s) for slot in slots]
                )
                self.assertEqual(statuses, [201, 409])
                booked = Appointment.objects.filter(availability_slot__in=slots)
                self.assertEqual(booked.count(), 1)
