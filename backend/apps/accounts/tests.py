import secrets
from datetime import timedelta

from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory, APITestCase
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts import authorization
from apps.accounts.models import Patient, User
from apps.accounts.permissions import (
    IsAdmin,
    IsDoctor,
    IsInUserScope,
    IsPatient,
    IsReceptionist,
)
from apps.ai_assistant.models import AISummary
from apps.appointments.models import Appointment, QueueEntry
from apps.clinics.models import Clinic, Department
from apps.doctors.models import AvailabilitySlot, Doctor
from apps.medical_records.models import MedicalRecord, Prescription
from apps.notifications.models import Notification


@override_settings(
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class AuthenticationTests(APITestCase):
    def setUp(self):
        # Throttle counts are kept in the cache.
        cache.clear()
        self.password = secrets.token_urlsafe(16)

    def post(self, name, data, access=None):
        headers = {"Authorization": f"Bearer {access}"} if access else {}
        return self.client.post(reverse(name), data, format="json", headers=headers)

    def login(self, username, password=None):
        return self.post(
            "auth-login",
            {"username": username, "password": password or self.password},
        )

    def refresh(self, token):
        return self.post("auth-token-refresh", {"refresh": token})

    def get_me(self, access=None):
        headers = {"Authorization": f"Bearer {access}"} if access else {}
        return self.client.get(reverse("auth-me"), headers=headers)

    def test_registration_creates_only_patient_accounts(self):
        data = {
            "username": "newpatient",
            "email": "newpatient@example.com",
            "first_name": "Asha",
            "last_name": "Sharma",
            "phone_number": "9000000001",
            "password": self.password,
            "confirm_password": self.password,
        }
        rejected = {
            "role": "ADMIN",
            "is_staff": True,
            "is_superuser": True,
            "clinic": "00000000-0000-0000-0000-000000000000",
            "confirm_password": "different",
        }
        for field, value in rejected.items():
            with self.subTest(field=field):
                response = self.post("auth-register", data | {field: value})
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.data)
        self.assertFalse(User.objects.exists())

        response = self.post("auth-register", data)

        self.assertEqual(response.status_code, 201)
        self.assertNotIn("password", response.data)
        user = User.objects.get()
        self.assertEqual(user.role, User.Role.PATIENT)
        self.assertFalse(user.is_staff or user.is_superuser)
        self.assertTrue(user.check_password(self.password))
        self.assertNotIn(self.password, user.password)
        self.assertTrue(Patient.objects.filter(user=user).exists())

        duplicate = data | {"username": "NewPatient", "email": "NEWPATIENT@example.com"}
        response = self.post("auth-register", duplicate)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.data), {"username", "email"})

    def test_all_roles_can_log_in_and_read_their_own_account(self):
        clinic = Clinic.objects.create(name="Test Clinic", branch_code="TEST")
        department = Department.objects.create(clinic=clinic, name="Dermatology")
        create_user = User.objects.create_user
        patient = Patient.objects.create(
            user=create_user("patient", password=self.password)
        )
        doctor = Doctor.objects.create(
            user=create_user("doctor", password=self.password, role="DOCTOR"),
            department=department,
            registration_number="TEST-001",
            consultation_fee=500,
        )
        create_user(
            "receptionist", password=self.password, role="RECEPTIONIST", clinic=clinic
        )
        create_user("admin", password=self.password, role="ADMIN")
        clinic_data = {"id": str(clinic.pk), "name": clinic.name}
        profiles = {
            "patient": {"patient_id": patient.pk},
            "doctor": {
                "doctor_id": doctor.pk,
                "department": {"id": str(department.pk), "name": department.name},
                "clinic": clinic_data,
            },
            "receptionist": {"clinic": clinic_data},
            "admin": None,
        }
        for username, profile in profiles.items():
            with self.subTest(username=username):
                response = self.login(username)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data["user"]["role"], username.upper())
                me = self.get_me(response.data["access"])
                self.assertEqual(me.status_code, 200)
                self.assertEqual(me.data["username"], username)
                self.assertEqual(me.data["profile"], profile)

        # The role comes from the database, and inactive users lose access.
        access = response.data["access"]
        User.objects.filter(username="admin").update(role="PATIENT")
        self.assertEqual(self.get_me(access).data["role"], "PATIENT")
        User.objects.filter(username="admin").update(is_active=False)

        failures = [
            self.login("patient", "wrong-password"),
            self.login("unknown"),
            self.login("admin"),
        ]
        for response in failures:
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.data, failures[0].data)
        for token in (None, "not-a-token", access):
            self.assertEqual(self.get_me(token).status_code, 401)

    def test_refresh_tokens_are_rotated_and_revoked(self):
        user = User.objects.create_user("patient", password=self.password)
        User.objects.create_user("other", password=self.password)
        first = self.login("patient").data
        other = self.login("other").data

        with self.subTest("rotation"):
            rotated = self.refresh(first["refresh"])
            self.assertEqual(rotated.status_code, 200)
            self.assertNotEqual(rotated.data["refresh"], first["refresh"])
            self.assertEqual(self.refresh(first["refresh"]).status_code, 401)
            self.assertEqual(self.get_me(rotated.data["access"]).status_code, 200)

        with self.subTest("logout"):
            logout = {"refresh": rotated.data["refresh"]}
            response = self.post("auth-logout", logout, other["access"])
            self.assertEqual(response.status_code, 403)
            response = self.post("auth-logout", logout, rotated.data["access"])
            self.assertEqual(response.status_code, 200)
            self.assertEqual(self.refresh(logout["refresh"]).status_code, 401)
            self.assertEqual(self.refresh("not-a-token").status_code, 401)

        with self.subTest("password change"):
            tokens = self.login("patient").data
            new_password = secrets.token_urlsafe(16)
            data = {
                "old_password": "wrong-password",
                "new_password": new_password,
                "confirm_password": new_password,
            }
            response = self.post("auth-change-password", data, tokens["access"])
            self.assertEqual(response.status_code, 400)
            data["old_password"] = self.password
            response = self.post("auth-change-password", data, tokens["access"])
            self.assertEqual(response.status_code, 200)
            self.assertEqual(self.get_me(tokens["access"]).status_code, 401)
            self.assertEqual(self.refresh(tokens["refresh"]).status_code, 401)
            self.assertEqual(self.login("patient").status_code, 401)

        with self.subTest("password changed outside the API"):
            # Django Admin saves the password without revoking refresh tokens.
            tokens = self.login("patient", new_password).data
            user.refresh_from_db()
            user.set_password(self.password)
            user.save()
            self.assertEqual(self.get_me(tokens["access"]).status_code, 401)
            self.assertEqual(self.refresh(tokens["refresh"]).status_code, 401)

        # Another user's tokens are not affected.
        self.assertEqual(self.refresh(other["refresh"]).status_code, 200)


class AccessControlTests(TestCase):
    """Uses views that exist only here, with real access tokens."""

    @classmethod
    def setUpTestData(cls):
        # North has two doctors and South has one. Each doctor sees one patient.
        north = Clinic.objects.create(name="North", branch_code="NORTH")
        south = Clinic.objects.create(name="South", branch_code="SOUTH")
        cls.users = {
            "admin": User.objects.create_user("admin", role="ADMIN"),
            "reception_north": User.objects.create_user(
                "reception_north", role="RECEPTIONIST", clinic=north
            ),
            "reception_south": User.objects.create_user(
                "reception_south", role="RECEPTIONIST", clinic=south
            ),
        }
        cls.records = {
            "north_1": cls.create_visit(north, "north_1"),
            "north_2": cls.create_visit(north, "north_2"),
            "south_1": cls.create_visit(south, "south_1"),
        }

    @classmethod
    def create_visit(cls, clinic, name):
        """Create a doctor, a patient and one of each record for their visit."""
        doctor_user = User.objects.create_user(f"doctor_{name}", role="DOCTOR")
        patient_user = User.objects.create_user(f"patient_{name}")
        cls.users |= {user.username: user for user in (doctor_user, patient_user)}
        doctor = Doctor.objects.create(
            user=doctor_user,
            department=Department.objects.create(clinic=clinic, name=name),
            registration_number=name,
            consultation_fee=500,
        )
        now = timezone.now()
        slot = AvailabilitySlot.objects.create(
            doctor=doctor, start_time=now, end_time=now + timedelta(minutes=30)
        )
        appointment = Appointment.objects.create(
            patient=Patient.objects.create(user=patient_user),
            availability_slot=slot,
            # Patients reach a medical record only after the consultation.
            status=Appointment.Status.COMPLETED,
        )
        record = MedicalRecord.objects.create(
            appointment=appointment, clinical_notes="Synthetic"
        )
        return {
            "managed_slots_for": slot,
            "appointments_for": appointment,
            "queue_entries_for": QueueEntry.objects.create(
                appointment=appointment,
                doctor=doctor,
                queue_date=timezone.localdate(now),
                token_number=1,
                checked_in_at=now,
            ),
            "medical_records_for": record,
            "prescriptions_for": Prescription.objects.create(medical_record=record),
            "ai_summaries_for": AISummary.objects.create(medical_record=record),
            "notifications_for": Notification.objects.create(user=patient_user),
        }

    def get(self, view, token=None, **kwargs):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        request = APIRequestFactory().get("/", headers=headers)
        return view.as_view()(request, **kwargs).status_code

    def get_with_permissions(self, permissions, token=None):
        class RoleView(APIView):
            permission_classes = permissions

            def get(self, request):
                return Response()

        return self.get(RoleView, token)

    def get_object(self, user, instance):
        """Request a detail view that relies on the object check alone."""

        class DetailView(generics.RetrieveAPIView):
            queryset = type(instance).objects.all()
            permission_classes = [IsInUserScope]

            def retrieve(self, request, *args, **kwargs):
                self.get_object()
                return Response()

        return self.get(DetailView, AccessToken.for_user(user), pk=instance.pk)

    def assert_scope(self, username, function_name, visits):
        """Check a scoped queryset, and that the object check agrees with it."""
        user = self.users[username]
        with self.subTest(user=username, scope=function_name):
            self.assertCountEqual(
                getattr(authorization, function_name)(user),
                [self.records[visit][function_name] for visit in visits],
            )
            for visit, records in self.records.items():
                self.assertEqual(
                    self.get_object(user, records[function_name]),
                    200 if visit in visits else 404,
                )

    def test_role_permissions_use_the_current_database_role(self):
        role_classes = {
            "patient_north_1": IsPatient,
            "doctor_north_1": IsDoctor,
            "reception_north": IsReceptionist,
            "admin": IsAdmin,
        }
        for username, own_class in role_classes.items():
            token = AccessToken.for_user(self.users[username])
            for role_class in role_classes.values():
                with self.subTest(user=username, permission=role_class.__name__):
                    self.assertEqual(
                        self.get_with_permissions([role_class], token),
                        200 if role_class is own_class else 403,
                    )
            with self.subTest(user=username, permission="combined"):
                self.assertEqual(
                    self.get_with_permissions([IsDoctor | IsReceptionist], token),
                    200 if own_class in (IsDoctor, IsReceptionist) else 403,
                )
        for permission in (*role_classes.values(), IsInUserScope):
            self.assertEqual(self.get_with_permissions([permission]), 401)

        # Django's own flags do not grant an application role.
        user = self.users["patient_north_1"]
        token = AccessToken.for_user(user)
        account = User.objects.filter(pk=user.pk)
        account.update(is_staff=True, is_superuser=True)
        self.assertEqual(self.get_with_permissions([IsAdmin], token), 403)

        # The same token follows changes to the role and the active flag.
        account.update(role="ADMIN")
        self.assertEqual(self.get_with_permissions([IsAdmin], token), 200)
        self.assertEqual(self.get_with_permissions([IsPatient], token), 403)
        account.update(is_active=False)
        self.assertEqual(self.get_with_permissions([IsAdmin], token), 401)

    def test_staff_reach_only_their_clinic_or_assigned_records(self):
        for scope in ("appointments_for", "queue_entries_for"):
            self.assert_scope("reception_north", scope, ["north_1", "north_2"])
            self.assert_scope("reception_south", scope, ["south_1"])
            self.assert_scope("admin", scope, ["north_1", "north_2", "south_1"])
        # north_2 is another doctor in the same clinic.
        for scope in self.records["north_1"]:
            if scope != "notifications_for":
                self.assert_scope("doctor_north_1", scope, ["north_1"])
        for username in ("reception_north", "admin", "patient_north_1"):
            self.assert_scope(username, "managed_slots_for", [])

    def test_clinical_and_personal_records_are_isolated(self):
        for scope in self.records["north_1"]:
            if scope not in ("managed_slots_for", "ai_summaries_for"):
                self.assert_scope("patient_north_1", scope, ["north_1"])
        self.assert_scope("patient_north_1", "ai_summaries_for", [])
        for username in ("reception_north", "admin"):
            for scope in (
                "medical_records_for",
                "prescriptions_for",
                "ai_summaries_for",
                "notifications_for",
            ):
                self.assert_scope(username, scope, [])

        # None of these users can reach anything, and none cause an error.
        former_doctor = self.users["doctor_north_1"]
        former_doctor.role = "PATIENT"
        inactive = self.users["patient_north_2"]
        inactive.is_active = False
        users = {
            "doctor without profile": User(role="DOCTOR"),
            "patient without profile": User(role="PATIENT"),
            "receptionist without clinic": User(role="RECEPTIONIST"),
            "former doctor": former_doctor,
            "inactive": inactive,
            "unknown role": User(role="UNKNOWN"),
            "anonymous": AnonymousUser(),
        }
        for description, user in users.items():
            for scope in authorization.SCOPES.values():
                with self.subTest(user=description, scope=scope.__name__):
                    self.assertFalse(scope(user).exists())

        # Types without a scope are refused, even for administrators.
        status = self.get_object(self.users["admin"], Clinic.objects.first())
        self.assertEqual(status, 403)
