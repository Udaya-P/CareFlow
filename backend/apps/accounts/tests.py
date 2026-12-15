import secrets

from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from apps.accounts.models import Patient, User
from apps.clinics.models import Clinic, Department
from apps.doctors.models import Doctor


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
