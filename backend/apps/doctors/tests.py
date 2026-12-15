from datetime import datetime, time, timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import Patient, User
from apps.appointments.models import Appointment
from apps.clinics.models import Clinic, Department
from apps.doctors.models import AvailabilitySlot, Doctor


class AvailabilityTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.clinics = {}
        cls.doctors = {}
        for code, is_active in (("NORTH", True), ("CLOSED", False)):
            clinic = Clinic.objects.create(
                name=code.title(), branch_code=code, is_active=is_active
            )
            department = Department.objects.create(clinic=clinic, name="General")
            cls.clinics[code] = clinic
            for number in (1, 2):
                username = f"{code.lower()}_{number}"
                cls.doctors[username] = Doctor.objects.create(
                    user=User.objects.create_user(
                        username, role="DOCTOR", first_name=username, last_name="Rao"
                    ),
                    department=department,
                    specialization="Dermatology" if number == 1 else "Orthopedics",
                    registration_number=username,
                    consultation_fee=500,
                )
        cls.receptionist = User.objects.create_user(
            "reception", role="RECEPTIONIST", clinic=cls.clinics["NORTH"]
        )
        cls.admin = User.objects.create_user("admin", role="ADMIN")
        cls.patient = Patient.objects.create(user=User.objects.create_user("patient"))
        cls.day = timezone.localdate() + timedelta(days=2)

    def at(self, hour, minute=0):
        return timezone.make_aware(datetime.combine(self.day, time(hour, minute)))

    def call(self, user, method, name, data=None, status=200, pk=None):
        self.client.force_authenticate(user)
        url = reverse(name, args=[pk] if pk else None)
        options = {} if method == "get" else {"format": "json"}
        response = getattr(self.client, method)(url, data, **options)
        self.assertEqual(response.status_code, status, response.data)
        return response.data

    def test_discovery_and_availability_management(self):
        north_1, north_2 = self.doctors["north_1"], self.doctors["north_2"]
        doctor, patient = north_1.user, self.patient.user

        # Discovery: open to every role, without inactive or private data.
        self.call(None, "get", "clinic-list", status=401)
        for user in (patient, doctor, self.receptionist, self.admin):
            clinics = self.call(user, "get", "clinic-list")["results"]
            self.assertEqual([clinic["name"] for clinic in clinics], ["North"])
        self.call(
            patient,
            "get",
            "clinic-departments",
            pk=self.clinics["CLOSED"].pk,
            status=404,
        )
        self.call(
            patient,
            "get",
            "doctor-detail",
            pk=self.doctors["closed_1"].pk,
            status=404,
        )
        Doctor.objects.filter(pk=north_2.pk).update(is_available=False)
        for filters, expected in (
            ({}, ["north_1", "north_2"]),
            ({"specialization": "dermatology"}, ["north_1"]),
            ({"is_available": "false"}, ["north_2"]),
            ({"search": "north_2 rao"}, ["north_2"]),
            ({"clinic": self.clinics["CLOSED"].pk}, []),
        ):
            with self.subTest(filters=filters):
                doctors = self.call(patient, "get", "doctor-list", filters)["results"]
                names = [item["name"].split()[0] for item in doctors]
                self.assertEqual(names, expected)
                self.assertFalse({"user", "username", "email"} & set().union(*doctors))
        self.call(patient, "get", "doctor-list", {"clinic": "x"}, status=400)

        # Creating slots: doctors only, and only for themselves.
        times = {"start_time": self.at(9), "end_time": self.at(9, 30)}
        for user in (patient, self.receptionist, self.admin):
            self.call(user, "post", "availability-slot-list", times, status=403)
        past = timezone.now() - timedelta(hours=1)
        for description, data in {
            "another doctor": times | {"doctor": str(north_2.pk)},
            "past": {"start_time": past, "end_time": past + timedelta(minutes=30)},
            "reversed": {"start_time": self.at(10), "end_time": self.at(9)},
            "too long": {"start_time": self.at(9), "end_time": self.at(15)},
        }.items():
            with self.subTest(slot=description):
                self.call(doctor, "post", "availability-slot-list", data, status=400)
        slot = self.call(doctor, "post", "availability-slot-list", times, status=201)
        self.assertEqual(AvailabilitySlot.objects.get().doctor, north_1)
        overlapping = {"start_time": self.at(9, 15), "end_time": self.at(9, 45)}
        self.call(doctor, "post", "availability-slot-list", overlapping, status=409)

        # Bulk creation makes every slot or none.
        bulk = {
            "start_date": self.day,
            "end_date": self.day,
            "sessions": [{"start_time": "09:00", "end_time": "12:00"}],
        }
        result = self.call(
            doctor, "post", "availability-slot-bulk", bulk, status=409
        )
        self.assertEqual(result["conflicts"][0]["slot_id"], slot["id"])
        self.assertEqual(AvailabilitySlot.objects.count(), 1)
        bulk["sessions"] = [{"start_time": "10:00", "end_time": "12:00"}]
        result = self.call(doctor, "post", "availability-slot-bulk", bulk, status=201)
        self.assertEqual(result["created"], 4)
        uneven = bulk | {"sessions": [{"start_time": "14:00", "end_time": "14:45"}]}
        self.call(doctor, "post", "availability-slot-bulk", uneven, status=400)

        # Only the owner can change a slot.
        for action in ("detail", "deactivate", "reactivate"):
            with self.subTest(other_doctor=action):
                method = "patch" if action == "detail" else "post"
                name = f"availability-slot-{action}"
                self.call(north_2.user, method, name, {}, pk=slot["id"], status=404)

        def change(action, status=200):
            name = f"availability-slot-{action}"
            return self.call(doctor, "post", name, pk=slot["id"], status=status)

        def edit(status):
            data = {"end_time": self.at(9, 45)}
            name = "availability-slot-detail"
            self.call(doctor, "patch", name, data, pk=slot["id"], status=status)

        def free_slots():
            found = self.call(
                patient,
                "get",
                "doctor-availability",
                {"date_from": self.day, "date_to": self.day},
                pk=north_1.pk,
            )
            return {item["id"] for item in found}

        edit(200)
        self.assertEqual(len(free_slots()), 5)
        self.assertFalse(change("deactivate")["is_active"])
        self.assertNotIn(slot["id"], free_slots())
        edit(409)
        self.assertTrue(change("reactivate")["is_active"])

        # A booked slot is hidden and fixed. Its history keeps the times fixed.
        appointment = Appointment.objects.create(
            patient=self.patient, availability_slot_id=slot["id"]
        )
        self.assertNotIn(slot["id"], free_slots())
        change("deactivate", status=409)
        edit(409)
        appointment.status = "CANCELLED"
        appointment.cancelled_at = timezone.now()
        appointment.save()
        self.assertIn(slot["id"], free_slots())
        edit(409)
        change("deactivate")

        # Started slots and doctors who are not accepting bookings have none free.
        AvailabilitySlot.objects.create(
            doctor=north_1, start_time=past, end_time=past + timedelta(minutes=30)
        )
        found = self.call(patient, "get", "doctor-availability", pk=north_1.pk)
        self.assertEqual(len(found), 4)
        Doctor.objects.filter(pk=north_1.pk).update(is_available=False)
        self.assertEqual(free_slots(), set())
