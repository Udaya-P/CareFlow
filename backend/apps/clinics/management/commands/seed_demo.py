import os
import random
import uuid
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta
from itertools import cycle

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts.models import Patient, User
from apps.ai_assistant.models import AISummary
from apps.appointments.models import Appointment, QueueEntry
from apps.clinics import demo_data, seed_data
from apps.clinics.models import Clinic
from apps.clinics.seeding import (
    active_seeded_doctors,
    check_password_strength,
    create_user,
    receptionist_username,
    require_debug,
    save_all_or_nothing,
    seeded_registration_numbers,
    slot_times_on,
)
from apps.doctors.models import AvailabilitySlot, Doctor
from apps.medical_records.models import MedicalRecord, Prescription
from apps.notifications.models import Notification

NAMESPACE = uuid.uuid5(uuid.NAMESPACE_DNS, "seed-demo.careflow.example.com")
RANDOM_SEED = "careflow-demo"
HISTORY_DAYS = 60

# Each record is identified by its kind and number, so these counts are also
# how an incomplete dataset is detected.
EXPECTED = {
    "user": (User, "Patient accounts", len(demo_data.PATIENTS)),
    "patient": (Patient, "Patient profiles", len(demo_data.PATIENTS)),
    "appointment": (Appointment, "Appointments", 150),
    "queue": (QueueEntry, "Queue entries", 74),
    "record": (MedicalRecord, "Medical records", 50),
    "prescription": (Prescription, "Prescriptions", 80),
    "summary": (AISummary, "AI summaries", 30),
    "notification": (Notification, "Notifications", 200),
}

COMPLETED = 60
NO_SHOW = 10
SKIPPED = 4  # No-shows who checked in and left before being seen.
CONFIRMED = 25
BOOKED = 30
PAST_CANCELLED = 8
FUTURE_CANCELLED = 7
PAST_REBOOKED = 3
FUTURE_REBOOKED = 2
IN_PROGRESS = 4
CALLED = 2
WAITING = 4
LIVE = IN_PROGRESS + CALLED + WAITING

# How many of the 50 medical records get 0, 1, 2 and 3 prescriptions.
PRESCRIPTIONS_PER_RECORD = [0] * 10 + [1] * 10 + [2] * 20 + [3] * 10

NOTIFICATION_COUNTS = {
    Notification.Type.APPOINTMENT_BOOKED: 60,
    Notification.Type.APPOINTMENT_CONFIRMED: 40,
    Notification.Type.APPOINTMENT_CANCELLED: 15,
    Notification.Type.APPOINTMENT_REMINDER: 40,
    Notification.Type.QUEUE_UPDATE: 25,
    Notification.Type.GENERAL: 20,
}


def demo_id(kind, number):
    return uuid.uuid5(NAMESPACE, f"{kind}:{number:03d}")


def demo_text(text):
    return f"{demo_data.PREFIX} {text}"


class Command(BaseCommand):
    help = (
        "Create a one-time set of synthetic patients, appointments and clinical "
        "records. Existing records are never changed. Development only."
    )

    def handle(self, *args, **options):
        require_debug("seed_demo")
        if os.environ.get("SEED_DEMO_ENABLED", "").strip().lower() != "true":
            raise CommandError("Set SEED_DEMO_ENABLED=True in your .env file first.")

        if self.demo_dataset_exists():
            self.stdout.write(
                self.style.SUCCESS(
                    "The demo dataset is already complete. Nothing was created."
                )
            )
            return

        self.load_password()
        self.check_prerequisites()

        self.now = timezone.now()
        self.random = random.Random(RANDOM_SEED)
        self.created = Counter()
        with save_all_or_nothing():
            self.load_schedule()
            self.create_patients()
            self.create_appointments()
            self.create_queue_entries()
            self.create_medical_records()
            self.create_ai_summaries()
            self.create_notifications()
        self.print_summary()

    # Checks

    def demo_dataset_exists(self):
        """Return False if there is no demo data, and fail if some is missing."""
        missing = {}
        for kind, (model, label, count) in EXPECTED.items():
            ids = {demo_id(kind, number): number for number in range(1, count + 1)}
            found = set(model.objects.filter(pk__in=ids).values_list("pk", flat=True))
            missing[kind] = [number for pk, number in ids.items() if pk not in found]

        if all(len(missing[kind]) == EXPECTED[kind][2] for kind in EXPECTED):
            return False

        self.stdout.write("Existing demo dataset\n\n")
        for kind, (_, label, count) in EXPECTED.items():
            line = f"{label + ':':<20}{count - len(missing[kind])} of {count}"
            if missing[kind]:
                numbers = ", ".join(f"{number:03d}" for number in missing[kind])
                line += f"  missing {kind}: {numbers}"
            self.stdout.write(line)
        self.stdout.write("")

        if any(missing.values()):
            raise CommandError(
                "The demo dataset is incomplete. Nothing was created, changed or "
                "repaired. The missing records are listed above."
            )
        return True

    def load_password(self):
        name = "SEED_PATIENT_PASSWORD"
        self.password = os.environ.get(name, "")
        if not self.password:
            raise CommandError(f"Set {name} in your .env file first.")
        check_password_strength(name, self.password)
        for other in ("SEED_STAFF_PASSWORD", "SEED_ADMIN_PASSWORD"):
            if self.password == os.environ.get(other):
                raise CommandError(f"{name} and {other} must be different.")

    def check_prerequisites(self):
        branch_codes = [clinic["branch_code"] for clinic in seed_data.CLINICS]
        registrations = seeded_registration_numbers()
        receptionists = [receptionist_username(clinic) for clinic in seed_data.CLINICS]
        if (
            Clinic.objects.filter(branch_code__in=branch_codes).count()
            < len(branch_codes)
            or Doctor.objects.filter(registration_number__in=registrations).count()
            < len(registrations)
            or User.objects.filter(username__in=receptionists).count()
            < len(receptionists)
        ):
            raise CommandError(
                "Initial clinics or staff are missing. Run seed_initial first."
            )
        if not active_seeded_doctors().exists():
            raise CommandError("There are no active seeded doctors to book.")

    # Saving

    def save(self, kind, instance, **timestamps):
        """Validate and insert a demo record, then set its historical timestamps.

        auto_now and auto_now_add replace values passed to save(), but not
        values passed to QuerySet.update().
        """
        self.created[kind] += 1
        instance.pk = demo_id(kind, self.created[kind])
        instance.full_clean()
        instance.save(force_insert=True)
        type(instance).objects.filter(pk=instance.pk).update(**timestamps)
        for name, value in timestamps.items():
            setattr(instance, name, value)
        return instance

    def until_now(self, moment):
        return min(moment, self.now)

    def after(self, moment, minimum, maximum):
        """Return a time between two numbers of minutes after a moment."""
        return moment + timedelta(minutes=self.random.randint(minimum, maximum))

    # Schedule

    def load_schedule(self):
        self.today = timezone.localdate(self.now)
        self.doctors = list(
            active_seeded_doctors()
            .select_related("user", "department__clinic")
            .order_by("registration_number")
        )
        self.slots = defaultdict(list)
        for slot in AvailabilitySlot.objects.filter(
            doctor__in=self.doctors,
            end_time__gt=self.now - timedelta(days=HISTORY_DAYS + 1),
        ).order_by("start_time"):
            self.slots[slot.doctor_id].append(slot)
        # Slots with any appointment, including cancelled ones, are left alone.
        self.used_slots = set(
            Appointment.objects.values_list("availability_slot_id", flat=True)
        )
        self.patient_dates = defaultdict(set)

        doctors = self.doctors.copy()
        self.random.shuffle(doctors)
        self.doctor_cycle = cycle(doctors)

    def take_slot(self, doctor, start, end):
        """Reuse a free matching slot or create one. Return None if not possible."""
        for slot in self.slots[doctor.pk]:
            if slot.start_time == start and slot.end_time == end:
                if not slot.is_active or slot.pk in self.used_slots:
                    return None
                self.used_slots.add(slot.pk)
                return slot
            if slot.is_active and slot.start_time < end and slot.end_time > start:
                return None
        created_at = start - timedelta(days=30)
        slot = self.save(
            "slot",
            AvailabilitySlot(doctor=doctor, start_time=start, end_time=end),
            created_at=created_at,
            updated_at=created_at,
        )
        self.slots[doctor.pk].append(slot)
        self.used_slots.add(slot.pk)
        return slot

    def take_past_slot(self, today_only=False):
        for _ in range(500):
            doctor = next(self.doctor_cycle)
            offset = 0 if today_only else self.random.randint(0, HISTORY_DAYS)
            finished = [
                times
                for times in slot_times_on(self.today - timedelta(days=offset))
                if times[1] <= self.now
            ]
            if finished:
                slot = self.take_slot(doctor, *self.random.choice(finished))
                if slot:
                    return slot
            elif today_only:
                break
        if today_only:
            return self.take_past_slot()
        raise CommandError("Nothing was saved. There are too few free past slots.")

    def take_future_slots(self, count):
        free = {
            doctor.pk: [
                slot
                for slot in self.slots[doctor.pk]
                if slot.is_active
                and slot.start_time > self.now
                and slot.pk not in self.used_slots
            ]
            for doctor in self.doctors
        }
        if sum(len(slots) for slots in free.values()) < count:
            raise CommandError(
                "Nothing was saved. There are too few free upcoming slots. "
                "Run seed_initial --days 14 first."
            )
        chosen = []
        while len(chosen) < count:
            slots = free[next(self.doctor_cycle).pk]
            if slots:
                chosen.append(slots.pop(self.random.randrange(len(slots))))
        self.used_slots.update(slot.pk for slot in chosen)
        return chosen

    def take_live_slots(self):
        """Return current slots for up to ten doctors, or none when closed."""
        current = next(
            (
                (start, end)
                for start, end in slot_times_on(self.today)
                if start <= self.now < end
            ),
            None,
        )
        if not current:
            return []
        busy = set(
            QueueEntry.objects.filter(
                status=QueueEntry.Status.IN_CONSULTATION
            ).values_list("doctor_id", flat=True)
        )
        # Take one doctor from each clinic in turn.
        by_clinic = defaultdict(list)
        for doctor in self.doctors:
            if doctor.pk not in busy:
                by_clinic[doctor.department.clinic_id].append(doctor)
        ordered = [
            doctor
            for position in range(len(self.doctors))
            for doctors in by_clinic.values()
            for doctor in doctors[position : position + 1]
        ]
        slots = []
        for doctor in ordered:
            if len(slots) == LIVE:
                break
            slot = self.take_slot(doctor, *current)
            if slot:
                slots.append(slot)
        return slots

    # Records

    def create_patients(self):
        self.patients = []
        for number, (first, last, gender, year) in enumerate(
            demo_data.PATIENTS, start=1
        ):
            joined_at = self.now - timedelta(
                days=self.random.randint(75, 120), minutes=self.random.randint(0, 600)
            )
            username = f"demo.{first}.{last}".lower()
            self.created["user"] += 1
            user = create_user(
                username,
                f"{username}@{seed_data.EMAIL_DOMAIN}",
                self.password,
                id=demo_id("user", number),
                role=User.Role.PATIENT,
                first_name=first,
                last_name=last,
                phone_number=f"+91 00000 01{number:03d}",
                date_joined=joined_at,
            )
            User.objects.filter(pk=user.pk).update(
                created_at=joined_at, updated_at=joined_at
            )
            patient = Patient(
                user=user,
                date_of_birth=date(
                    year, self.random.randint(1, 12), self.random.randint(1, 28)
                ),
                gender=gender,
                blood_group=self.random.choice([*Patient.BloodGroup.values, ""]),
                address=(
                    f"{number} Sample Street, "
                    f"{self.random.choice(demo_data.NEIGHBOURHOODS)}, Bengaluru"
                ),
                emergency_contact_name=f"Demo Contact {number:02d}",
                emergency_contact_number=f"+91 00000 02{number:03d}",
            )
            self.patients.append(
                self.save(
                    "patient", patient, created_at=joined_at, updated_at=joined_at
                )
            )

    def choose_patient(self, slot):
        """Choose the least-booked patient who has no visit on the same day."""
        day = timezone.localdate(slot.start_time)
        free = [p for p in self.patients if day not in self.patient_dates[p.pk]]
        if not free:
            raise CommandError(
                "Nothing was saved. Upcoming availability covers too few days. "
                "Run seed_initial --days 14 first."
            )
        fewest = min(len(self.patient_dates[p.pk]) for p in free)
        patient = self.random.choice(
            [p for p in free if len(self.patient_dates[p.pk]) == fewest]
        )
        self.patient_dates[patient.pk].add(day)
        return patient

    def create_appointment(self, slot, status, booked_at, **fields):
        doctor = next(d for d in self.doctors if d.pk == slot.doctor_id)
        department_code = doctor.registration_number.split("-")[3]
        visit = self.random.choice(demo_data.VISITS[department_code])
        appointment = self.save(
            "appointment",
            Appointment(
                patient=self.choose_patient(slot),
                availability_slot=slot,
                reason_for_visit=demo_text(visit["reason"]),
                status=status,
                **fields,
            ),
            booked_at=booked_at,
            updated_at=fields.get("cancelled_at") or booked_at,
        )
        # Kept in memory for the records created later.
        appointment.visit = visit
        appointment.doctor = doctor
        self.appointments.append(appointment)
        return appointment

    def booked_before(self, slot):
        """Return a daytime booking time two to ten days before a slot."""
        day = timezone.localdate(slot.start_time) - timedelta(
            days=self.random.randint(2, 10)
        )
        opening = datetime.combine(day, time(8), tzinfo=timezone.get_default_timezone())
        return self.after(opening, 0, 12 * 60)

    def create_cancelled(self, slot, reference):
        cancelled_at = reference - timedelta(minutes=self.random.randint(2880, 4320))
        return self.create_appointment(
            slot,
            Appointment.Status.CANCELLED,
            cancelled_at - timedelta(minutes=self.random.randint(2880, 7200)),
            cancelled_at=cancelled_at,
            cancellation_reason=demo_text(
                self.random.choice(demo_data.CANCELLATION_REASONS)
            ),
        )

    def create_appointments(self):
        status = Appointment.Status
        self.appointments = []

        live_slots = self.take_live_slots()
        self.live_count = len(live_slots)
        for index, slot in enumerate(live_slots):
            self.create_appointment(
                slot,
                status.IN_PROGRESS if index < IN_PROGRESS else status.CHECKED_IN,
                self.booked_before(slot),
            )

        past_cancelled = [
            self.create_cancelled(slot, slot.start_time)
            for slot in [self.take_past_slot() for _ in range(PAST_CANCELLED)]
        ]
        # Visits that cannot be live are completed instead.
        completed = COMPLETED + LIVE - self.live_count
        for index in range(completed):
            if index < PAST_REBOOKED:
                released = past_cancelled[index]
                slot = released.availability_slot
                booked_at = self.after(released.cancelled_at, 120, 600)
            else:
                slot = self.take_past_slot(today_only=index < 10)
                booked_at = self.booked_before(slot)
            self.create_appointment(slot, status.COMPLETED, booked_at)
        for _ in range(NO_SHOW):
            slot = self.take_past_slot()
            self.create_appointment(slot, status.NO_SHOW, self.booked_before(slot))

        upcoming = CONFIRMED + BOOKED - FUTURE_REBOOKED
        future_slots = self.take_future_slots(FUTURE_CANCELLED + upcoming)
        bookings = []
        for index, slot in enumerate(future_slots[:FUTURE_CANCELLED]):
            released = self.create_cancelled(slot, self.now)
            if index < FUTURE_REBOOKED:
                bookings.append((slot, self.after(released.cancelled_at, 120, 600)))
        for slot in future_slots[FUTURE_CANCELLED:]:
            booked_at = self.now - timedelta(minutes=self.random.randint(1440, 8640))
            bookings.append((slot, booked_at))
        # The soonest visits are the confirmed ones.
        bookings.sort(key=lambda booking: (booking[0].start_time, booking[0].pk))
        for index, (slot, booked_at) in enumerate(bookings):
            self.create_appointment(
                slot,
                status.CONFIRMED if index < CONFIRMED else status.BOOKED,
                booked_at,
            )

        for appointment in self.appointments:
            appointment.confirmed_at = None
            if appointment.status not in (status.BOOKED, status.CANCELLED):
                appointment.confirmed_at = self.after(appointment.booked_at, 60, 720)
                self.set_updated_at(appointment, appointment.confirmed_at)
            if appointment.status == status.NO_SHOW:
                self.set_updated_at(appointment, appointment.availability_slot.end_time)

    def set_updated_at(self, appointment, moment):
        Appointment.objects.filter(pk=appointment.pk).update(updated_at=moment)
        appointment.updated_at = moment

    def create_queue_entries(self):
        status = Appointment.Status
        queue_status = QueueEntry.Status
        entries = []
        skipped = called = 0
        for appointment in self.appointments:
            start = appointment.availability_slot.start_time
            checked_in_at = start - timedelta(minutes=self.random.randint(5, 20))
            started_at = completed_at = None
            if appointment.status == status.COMPLETED:
                entry_status = queue_status.COMPLETED
                started_at = self.after(start, 0, 5)
                completed_at = self.after(started_at, 10, 25)
                last_event = completed_at
            elif appointment.status == status.IN_PROGRESS:
                entry_status = queue_status.IN_CONSULTATION
                started_at = self.until_now(self.after(start, 0, 5))
                last_event = started_at
            elif appointment.status == status.CHECKED_IN:
                entry_status = queue_status.WAITING
                last_event = checked_in_at
                if called < CALLED:
                    called += 1
                    entry_status = queue_status.CALLED
                    last_event = self.until_now(start)
            elif appointment.status == status.NO_SHOW and skipped < SKIPPED:
                skipped += 1
                entry_status = queue_status.SKIPPED
                last_event = appointment.availability_slot.end_time
            else:
                continue
            entries.append(
                (
                    appointment,
                    last_event,
                    QueueEntry(
                        appointment=appointment,
                        doctor=appointment.doctor,
                        queue_date=timezone.localdate(start),
                        status=entry_status,
                        checked_in_at=checked_in_at,
                        consultation_started_at=started_at,
                        consultation_completed_at=completed_at,
                    ),
                )
            )

        # Tokens follow check-in order and continue after any existing ones.
        last_token = {}
        for doctor_id, queue_date, token in QueueEntry.objects.values_list(
            "doctor_id", "queue_date", "token_number"
        ):
            key = (doctor_id, queue_date)
            last_token[key] = max(token, last_token.get(key, 0))

        self.queue_entries = []
        for appointment, last_event, entry in sorted(
            entries, key=lambda item: (item[2].checked_in_at, item[0].pk)
        ):
            key = (entry.doctor_id, entry.queue_date)
            last_token[key] = last_token.get(key, 0) + 1
            entry.token_number = last_token[key]
            self.save(
                "queue", entry, created_at=entry.checked_in_at, updated_at=last_event
            )
            self.set_updated_at(appointment, last_event)
            self.queue_entries.append(entry)

    def create_medical_records(self):
        completed = [
            entry
            for entry in self.queue_entries
            if entry.status == QueueEntry.Status.COMPLETED
        ]
        chosen = self.random.sample(completed, EXPECTED["record"][2])
        chosen.sort(key=lambda entry: (entry.consultation_completed_at, entry.pk))
        prescription_counts = PRESCRIPTIONS_PER_RECORD.copy()
        self.random.shuffle(prescription_counts)

        self.records = []
        for entry, prescription_count in zip(chosen, prescription_counts, strict=True):
            visit = entry.appointment.visit
            written_at = entry.consultation_completed_at
            follow_up_date = None
            if self.random.random() < 0.6:
                follow_up_date = entry.queue_date + timedelta(
                    days=self.random.choice([7, 14, 28])
                )
            record = self.save(
                "record",
                MedicalRecord(
                    appointment=entry.appointment,
                    symptoms=demo_text(visit["symptoms"]),
                    clinical_notes=demo_text(
                        f"Fictional notes for a visit about: {visit['reason']}. "
                        "Not based on a real patient."
                    ),
                    diagnosis=demo_text(visit["diagnosis"]),
                    treatment_plan=demo_text(visit["plan"]),
                    follow_up_date=follow_up_date,
                ),
                created_at=written_at,
                updated_at=written_at,
            )
            self.records.append(record)
            for name in self.random.sample(demo_data.MEDICATIONS, prescription_count):
                self.save(
                    "prescription",
                    Prescription(
                        medical_record=record,
                        medication_name=name,
                        dosage="Sample dose",
                        frequency="Sample schedule",
                        duration="Sample duration",
                        instructions=demo_text("Placeholder only. Not medical advice."),
                    ),
                    created_at=written_at,
                    updated_at=written_at,
                )

    def create_ai_summaries(self):
        status = AISummary.Status
        # Records are in date order, so the oldest have been reviewed and the
        # newest are still pending. Earlier attempts are kept as history.
        histories = (
            [[status.REJECTED, status.APPROVED]] * 3
            + [[status.APPROVED]] * 9
            + [[status.FAILED, status.GENERATED]] * 3
            + [[status.GENERATED]] * 5
        )
        pending = [[status.PENDING]] * 4
        records = self.records[: len(histories)] + self.records[-len(pending) :]
        for record, history in zip(records, histories + pending, strict=True):
            moment = record.created_at
            for summary_status in history:
                created_at = updated_at = self.until_now(self.after(moment, 1, 5))
                summary = AISummary(
                    medical_record=record,
                    model_name=demo_data.AI_MODEL_NAME,
                    status=summary_status,
                )
                if summary_status not in (status.PENDING, status.FAILED):
                    visit = record.appointment.visit
                    summary.summary_text = demo_text(
                        "Static example, not written by an AI model. Visit about: "
                        f"{visit['reason']}. {visit['diagnosis']}. {visit['plan']}"
                    )
                if summary_status in (status.APPROVED, status.REJECTED):
                    updated_at = self.until_now(self.after(created_at, 10, 180))
                    summary.reviewed_by = record.appointment.doctor
                    summary.reviewed_at = updated_at
                self.save(
                    "summary", summary, created_at=created_at, updated_at=updated_at
                )
                moment = updated_at

    def create_notifications(self):
        kinds = Notification.Type
        events = defaultdict(list)
        for patient in self.patients:
            events[kinds.GENERAL].append(
                (
                    patient,
                    None,
                    "Welcome to CareFlow",
                    "Your demo patient account is ready.",
                    patient.created_at,
                )
            )
        for appointment in self.appointments:
            start = appointment.availability_slot.start_time
            visit = (
                f"with {appointment.doctor} at "
                f"{appointment.doctor.department.clinic.name} on "
                f"{timezone.localtime(start):%d %b %Y at %H:%M}"
            )

            def add(kind, title, message, moment, appointment=appointment):
                events[kind].append(
                    (appointment.patient, appointment, title, message, moment)
                )

            add(
                kinds.APPOINTMENT_BOOKED,
                "Appointment booked",
                f"Your appointment {visit} is booked.",
                appointment.booked_at,
            )
            if appointment.cancelled_at:
                add(
                    kinds.APPOINTMENT_CANCELLED,
                    "Appointment cancelled",
                    f"Your appointment {visit} was cancelled.",
                    appointment.cancelled_at,
                )
                continue
            if appointment.confirmed_at:
                add(
                    kinds.APPOINTMENT_CONFIRMED,
                    "Appointment confirmed",
                    f"Your appointment {visit} is confirmed.",
                    appointment.confirmed_at,
                )
            remind_at = start - timedelta(days=1)
            if appointment.booked_at < remind_at <= self.now:
                add(
                    kinds.APPOINTMENT_REMINDER,
                    "Appointment reminder",
                    f"Reminder: you have an appointment {visit}.",
                    remind_at,
                )
        for entry in self.queue_entries:
            events[kinds.QUEUE_UPDATE].append(
                (
                    entry.appointment.patient,
                    entry.appointment,
                    "You are in the queue",
                    f"You are checked in. Your token number is {entry.token_number}.",
                    entry.checked_in_at,
                )
            )

        for kind, count in NOTIFICATION_COUNTS.items():
            for patient, appointment, title, message, sent_at in self.random.sample(
                events[kind], count
            ):
                is_read = (
                    sent_at < self.now - timedelta(days=1) and self.random.random() < 0.8
                )
                read_at = self.after(sent_at, 2, 600) if is_read else None
                self.save(
                    "notification",
                    Notification(
                        user=patient.user,
                        appointment=appointment,
                        notification_type=kind,
                        title=title,
                        message=demo_text(message),
                        is_read=is_read,
                        read_at=read_at,
                    ),
                    created_at=sent_at,
                )

    def print_summary(self):
        self.stdout.write("CareFlow synthetic demo data\n\n")
        for kind, (_, label, _) in EXPECTED.items():
            self.stdout.write(f"{label + ':':<20}{self.created[kind]} created")
        self.stdout.write(f"{'Historical slots:':<20}{self.created['slot']} created")

        self.stdout.write("\nAppointments by status")
        statuses = Counter(appointment.status for appointment in self.appointments)
        for value, label in Appointment.Status.choices:
            self.stdout.write(f"  {label + ':':<18}{statuses[value]}")
        if self.live_count < LIVE:
            self.stdout.write(
                f"\n{LIVE - self.live_count} of {LIVE} live visits were created as "
                "completed because no clinic session or free doctor was available."
            )
        self.stdout.write(self.style.SUCCESS("\nDemo seeding completed successfully."))
