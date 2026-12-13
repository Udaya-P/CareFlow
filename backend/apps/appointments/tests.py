from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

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
