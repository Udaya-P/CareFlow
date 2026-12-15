import os
from collections import Counter, defaultdict
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts.models import User
from apps.clinics import seed_data
from apps.clinics.models import Clinic, Department
from apps.clinics.seeding import (
    active_seeded_doctors,
    check_password_strength,
    create_user,
    receptionist_username,
    registration_number,
    require_debug,
    save_all_or_nothing,
    seeded_registration_numbers,
    slot_times_on,
)
from apps.doctors.models import AvailabilitySlot, Doctor

MAX_DAYS = 30


class Command(BaseCommand):
    help = (
        "Create the initial clinics, departments, staff and availability slots. "
        "Safe to run again: existing records are never changed. Development only."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--days",
            type=int,
            default=7,
            help=f"Days of availability to create, including today (1-{MAX_DAYS}).",
        )

    def handle(self, *args, **options):
        require_debug("seed_initial")
        days = options["days"]
        if not 1 <= days <= MAX_DAYS:
            raise CommandError(f"--days must be between 1 and {MAX_DAYS}.")

        self.counts = defaultdict(Counter)
        self.inactive_doctors = 0
        with save_all_or_nothing():
            self.load_credentials()
            clinics = self.seed_clinics()
            departments = self.seed_departments(clinics)
            self.seed_doctors(departments)
            self.seed_receptionists(clinics)
            self.seed_administrator()
            self.seed_availability(days)

        self.print_summary()

    def load_credentials(self):
        """Check every required credential before anything is created."""
        self.admin_username = os.environ.get("SEED_ADMIN_USERNAME", "").strip()
        self.admin_email = os.environ.get("SEED_ADMIN_EMAIL", "").strip()
        self.admin_password = os.environ.get("SEED_ADMIN_PASSWORD", "")
        self.staff_password = os.environ.get("SEED_STAFF_PASSWORD", "")

        self.needs_admin = not User.objects.filter(
            role=User.Role.ADMIN, is_active=True
        ).exists()
        registrations = seeded_registration_numbers()
        receptionists = [receptionist_username(clinic) for clinic in seed_data.CLINICS]
        needs_staff = Doctor.objects.filter(
            registration_number__in=registrations
        ).count() < len(registrations) or User.objects.filter(
            username__in=receptionists
        ).count() < len(receptionists)

        required = {}
        if self.needs_admin:
            required["SEED_ADMIN_USERNAME"] = self.admin_username
            required["SEED_ADMIN_EMAIL"] = self.admin_email
            required["SEED_ADMIN_PASSWORD"] = self.admin_password
        if needs_staff:
            required["SEED_STAFF_PASSWORD"] = self.staff_password

        missing = [name for name, value in required.items() if not value]
        if missing:
            raise CommandError(
                f"Set these variables in your .env file first: {', '.join(missing)}."
            )
        for name, value in required.items():
            if name.endswith("_PASSWORD"):
                check_password_strength(name, value)
        if (
            required
            and self.admin_password
            and self.admin_password == self.staff_password
        ):
            raise CommandError(
                "SEED_ADMIN_PASSWORD and SEED_STAFF_PASSWORD must be different."
            )

    def seed_clinics(self):
        clinics = {}
        for data in seed_data.CLINICS:
            clinic = Clinic.objects.filter(branch_code=data["branch_code"]).first()
            if clinic:
                self.counts["Clinics"]["existing"] += 1
            else:
                clinic = Clinic(
                    name=f"CareFlow {data['area']}",
                    branch_code=data["branch_code"],
                    address=data["address"],
                    city=seed_data.CITY,
                    phone_number=data["phone_number"],
                    email=f"{data['area'].lower()}@{seed_data.EMAIL_DOMAIN}",
                )
                clinic.full_clean()
                clinic.save()
                self.counts["Clinics"]["created"] += 1
            clinics[data["code"]] = clinic
        return clinics

    def seed_departments(self, clinics):
        departments = {}
        for clinic_code, clinic in clinics.items():
            for data in seed_data.DEPARTMENTS:
                department = Department.objects.filter(
                    clinic=clinic, name=data["name"]
                ).first()
                if department:
                    self.counts["Departments"]["existing"] += 1
                else:
                    department = Department(
                        clinic=clinic,
                        name=data["name"],
                        description=data["description"],
                    )
                    department.full_clean()
                    department.save()
                    self.counts["Departments"]["created"] += 1
                departments[clinic_code, data["code"]] = department
        return departments

    def seed_doctors(self, departments):
        department_data = {data["code"]: data for data in seed_data.DEPARTMENTS}
        for (clinic_code, department_code), people in seed_data.DOCTORS.items():
            data = department_data[department_code]
            for position, (first_name, last_name, years) in enumerate(people, start=1):
                registration = registration_number(
                    clinic_code, department_code, position
                )
                doctor = Doctor.objects.filter(registration_number=registration).first()
                if doctor:
                    self.counts["Doctors"]["existing"] += 1
                else:
                    username = f"dr.{first_name}.{last_name}".lower()
                    user = create_user(
                        username,
                        f"{username}@{seed_data.EMAIL_DOMAIN}",
                        self.staff_password,
                        role=User.Role.DOCTOR,
                        first_name=first_name,
                        last_name=last_name,
                    )
                    doctor = Doctor(
                        user=user,
                        department=departments[clinic_code, department_code],
                        specialization=data["specialization"],
                        qualification=data["qualification"],
                        registration_number=registration,
                        years_of_experience=years,
                        consultation_fee=data["consultation_fee"],
                    )
                    doctor.full_clean()
                    doctor.save()
                    self.counts["Doctors"]["created"] += 1

    def seed_receptionists(self, clinics):
        for data in seed_data.CLINICS:
            username = receptionist_username(data)
            user = User.objects.filter(username=username).first()
            if user:
                if user.role != User.Role.RECEPTIONIST:
                    raise CommandError(
                        f"Nothing was saved. {username} exists but is not a receptionist."
                    )
                self.counts["Receptionists"]["existing"] += 1
                continue
            first_name, last_name = seed_data.RECEPTIONISTS[data["code"]]
            create_user(
                username,
                f"{username}@{seed_data.EMAIL_DOMAIN}",
                self.staff_password,
                role=User.Role.RECEPTIONIST,
                clinic=clinics[data["code"]],
                first_name=first_name,
                last_name=last_name,
            )
            self.counts["Receptionists"]["created"] += 1

    def seed_administrator(self):
        if not self.needs_admin:
            self.counts["Administrators"]["existing"] += User.objects.filter(
                role=User.Role.ADMIN, is_active=True
            ).count()
            return
        # Managing every record in Django Admin needs both flags. They are
        # separate from the application's ADMIN role.
        create_user(
            self.admin_username,
            self.admin_email,
            self.admin_password,
            role=User.Role.ADMIN,
            is_staff=True,
            is_superuser=True,
        )
        self.counts["Administrators"]["created"] += 1

    def seed_availability(self, days):
        counts = self.counts["Availability slots"]
        slot_times = self.get_slot_times(days)
        if not slot_times:
            return

        active_doctors = active_seeded_doctors()
        self.inactive_doctors = len(seeded_registration_numbers()) - len(active_doctors)

        existing = defaultdict(list)
        for slot in AvailabilitySlot.objects.filter(
            doctor__in=active_doctors,
            start_time__lt=slot_times[-1][1],
            end_time__gt=slot_times[0][0],
        ):
            existing[slot.doctor_id].append(slot)

        new_slots = []
        for doctor in active_doctors:
            identical = {(s.start_time, s.end_time) for s in existing[doctor.pk]}
            active = [s for s in existing[doctor.pk] if s.is_active]
            for start, end in slot_times:
                if (start, end) in identical:
                    counts["existing"] += 1
                elif any(s.start_time < end and s.end_time > start for s in active):
                    counts["skipped"] += 1
                else:
                    new_slots.append(
                        AvailabilitySlot(doctor=doctor, start_time=start, end_time=end)
                    )
        # PostgreSQL constraints still check every row in a bulk insert.
        AvailabilitySlot.objects.bulk_create(new_slots, batch_size=1000)
        counts["created"] += len(new_slots)

    def get_slot_times(self, days):
        now = timezone.now()
        today = timezone.localdate(now, timezone.get_default_timezone())
        return [
            (start, end)
            for offset in range(days)
            for start, end in slot_times_on(today + timedelta(days=offset))
            if start > now
        ]

    def print_summary(self):
        self.stdout.write("CareFlow initial database seeding\n\n")
        for label in (
            "Clinics",
            "Departments",
            "Doctors",
            "Receptionists",
            "Administrators",
            "Availability slots",
        ):
            counts = self.counts[label]
            line = f"{counts['created']} created, {counts['existing']} existing"
            if counts["skipped"]:
                line += f", {counts['skipped']} skipped (overlap another slot)"
            self.stdout.write(f"{label + ':':<20}{line}")
        if self.inactive_doctors:
            self.stdout.write(
                f"\nInactive doctors given no new slots: {self.inactive_doctors}"
            )
        self.stdout.write(
            self.style.SUCCESS("\nInitial seeding completed successfully.")
        )
