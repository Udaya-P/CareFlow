from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import Patient, User
from apps.appointments.models import Appointment, QueueEntry
from apps.clinics.models import Clinic, Department
from apps.doctors.models import AvailabilitySlot, Doctor
from apps.medical_records.models import MedicalRecord, Prescription


class ConsultationTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        clinic = Clinic.objects.create(name="Test Clinic", branch_code="TEST")
        department = Department.objects.create(clinic=clinic, name="General")
        cls.doctor, cls.other_doctor = (
            Doctor.objects.create(
                user=User.objects.create_user(name, role="DOCTOR"),
                department=department,
                registration_number=name,
                consultation_fee=500,
            )
            for name in ("doctor", "other_doctor")
        )
        cls.patient, cls.other_patient = (
            User.objects.create_user(name) for name in ("patient", "other_patient")
        )
        cls.staff = [
            User.objects.create_user("reception", role="RECEPTIONIST", clinic=clinic),
            User.objects.create_user("admin", role="ADMIN"),
        ]
        now = timezone.now()
        Patient.objects.create(user=cls.other_patient)
        cls.appointment = Appointment.objects.create(
            patient=Patient.objects.create(user=cls.patient),
            availability_slot=AvailabilitySlot.objects.create(
                doctor=cls.doctor, start_time=now, end_time=now + timedelta(minutes=30)
            ),
            status="CHECKED_IN",
        )
        cls.entry = QueueEntry.objects.create(
            appointment=cls.appointment,
            doctor=cls.doctor,
            queue_date=timezone.localdate(now),
            token_number=1,
            status="CALLED",
            checked_in_at=now,
        )

    def call(self, user, method, name, pk=None, data=None, status=200):
        self.client.force_authenticate(user)
        url = reverse(name, args=[pk] if pk else None)
        response = getattr(self.client, method)(url, data, format="json")
        self.assertEqual(response.status_code, status, response.data)
        return response.data

    def test_consultation_and_clinical_records(self):
        doctor, other = self.doctor.user, self.other_doctor.user
        today = timezone.localdate()
        record_data = {
            "appointment_id": str(self.appointment.pk),
            "clinical_notes": "Internal notes",
            "diagnosis": "Example",
        }
        prescription_data = {
            "medication_name": "Example Medication A",
            "dosage": "Example",
            "frequency": "Example",
            "duration": "Example",
        }

        def create(user, status, **extra):
            return self.call(
                user,
                "post",
                "medical-record-list",
                data=record_data | extra,
                status=status,
            )

        def finish(status):
            name = "queue-complete-consultation"
            return self.call(doctor, "post", name, self.entry.pk, status=status)

        # A record needs a consultation in progress, and completing needs a record.
        create(doctor, 409)
        self.call(doctor, "post", "queue-start-consultation", self.entry.pk)
        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.status, "IN_PROGRESS")
        finish(409)
        for user in (self.patient, *self.staff):
            create(user, 403)
        create(other, 404)
        for extra in (
            {"patient": str(self.other_patient.pk)},
            {"clinical_notes": ""},
            {"follow_up_date": str(today)},
            {"follow_up_date": str(today + timedelta(days=1000))},
        ):
            with self.subTest(rejected=extra):
                create(doctor, 400, **extra)
        record = create(doctor, 201, follow_up_date=str(today + timedelta(days=7)))
        create(doctor, 409)

        # Prescriptions, including removing one added by mistake.
        def add(user, status):
            name = "medical-record-prescriptions"
            return self.call(
                user, "post", name, record["id"], prescription_data, status
            )

        for user, status in ((self.patient, 403), (self.staff[0], 403), (other, 404)):
            add(user, status)
        kept, mistake = add(doctor, 201)["id"], add(doctor, 201)["id"]
        for user, status in (
            (self.patient, 403),
            (self.staff[1], 403),
            (other, 404),
            (doctor, 204),
            (doctor, 404),
        ):
            with self.subTest(deleted_by=user.username, expected=status):
                self.call(
                    user, "delete", "prescription-detail", mistake, status=status
                )
        self.assertEqual(str(Prescription.objects.get().pk), kept)

        changes = {
            "medical-record-detail": (record["id"], {"diagnosis": "Changed"}),
            "prescription-detail": (kept, {"dosage": "Changed"}),
        }
        views = {
            **{name: pk for name, (pk, _) in changes.items()},
            "medical-record-prescriptions": record["id"],
        }
        for name, (pk, data) in changes.items():
            with self.subTest(changed=name):
                self.call(other, "patch", name, pk, data, 404)
                self.call(self.patient, "patch", name, pk, data, 403)
                moved = {"medical_record": record["id"], "appointment_id": pk}
                self.call(doctor, "patch", name, pk, moved, 400)
                self.call(doctor, "patch", name, pk, data)

        def check_reading(patient_status):
            for name, pk in views.items():
                for user, status in (
                    (doctor, 200),
                    (other, 404),
                    (self.patient, patient_status),
                    (self.other_patient, 404),
                    (self.staff[0], 403),
                    (self.staff[1], 403),
                ):
                    with self.subTest(view=name, user=user.username):
                        self.call(user, "get", name, pk, status=status)

        # Patients can read their record only once it is final, and never the notes.
        check_reading(patient_status=404)
        self.assertEqual(
            self.call(self.patient, "get", "medical-record-list")["count"], 0
        )
        self.assertEqual(finish(200)["status"], "COMPLETED")
        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.status, "COMPLETED")
        check_reading(patient_status=200)
        for user, sees_notes in ((doctor, True), (self.patient, False)):
            [listed] = self.call(user, "get", "medical-record-list")["results"]
            detail = self.call(user, "get", "medical-record-detail", record["id"])
            for item in (listed, detail):
                self.assertEqual("clinical_notes" in item, sees_notes)
                self.assertEqual(item["diagnosis"], "Changed")
                self.assertEqual(len(item["prescriptions"]), 1)

        # Nothing can change afterwards.
        finish(409)
        add(doctor, 409)
        self.call(doctor, "delete", "prescription-detail", kept, status=409)
        for name, (pk, data) in changes.items():
            self.call(doctor, "patch", name, pk, data, 409)
        self.assertEqual(MedicalRecord.objects.count(), 1)
        self.assertEqual(Prescription.objects.count(), 1)
