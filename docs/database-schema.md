# CareFlow database schema

CareFlow has 12 application models stored in PostgreSQL through the Django ORM. Django's own tables (groups, permissions, sessions, admin log and migrations) are additional and not covered here.

- [ER diagram](#er-diagram)
- [Conventions](#conventions)
- [Models](#models)
- [Relationships and deletion](#relationships-and-deletion)
- [Constraints](#constraints)
- [Indexes](#indexes)
- [Where each rule is enforced](#where-each-rule-is-enforced)
- [Design decisions](#design-decisions)
- [Migrations and the btree_gist extension](#migrations-and-the-btree_gist-extension)

## ER diagram

`PK` is a primary key, `FK` a foreign key and `UK` a unique column.

```mermaid
erDiagram
    CLINIC |o--o{ USER : "assigns receptionists"
    CLINIC ||--o{ DEPARTMENT : contains
    DEPARTMENT ||--o{ DOCTOR : includes
    USER ||--o| PATIENT : "has profile"
    USER ||--o| DOCTOR : "has profile"
    DOCTOR ||--o{ AVAILABILITY_SLOT : provides
    PATIENT ||--o{ APPOINTMENT : books
    AVAILABILITY_SLOT ||--o{ APPOINTMENT : "reserved for"
    APPOINTMENT ||--o| QUEUE_ENTRY : generates
    DOCTOR ||--o{ QUEUE_ENTRY : "has queue"
    APPOINTMENT ||--o| MEDICAL_RECORD : produces
    MEDICAL_RECORD ||--o{ PRESCRIPTION : contains
    MEDICAL_RECORD ||--o{ AI_SUMMARY : generates
    DOCTOR |o--o{ AI_SUMMARY : reviews
    USER ||--o{ NOTIFICATION : receives
    APPOINTMENT |o--o{ NOTIFICATION : triggers

    CLINIC {
        uuid id PK
        varchar name
        varchar branch_code UK
        text address
        varchar city
        varchar phone_number
        varchar email
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }
    DEPARTMENT {
        uuid id PK
        uuid clinic_id FK "unique with name"
        varchar name
        text description
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }
    USER {
        uuid id PK
        varchar username UK
        varchar password "hashed"
        varchar first_name
        varchar last_name
        varchar email
        boolean is_active
        boolean is_staff
        boolean is_superuser
        timestamptz last_login "nullable"
        timestamptz date_joined
        varchar role
        varchar phone_number
        uuid clinic_id FK "nullable, receptionists only"
        timestamptz created_at
        timestamptz updated_at
    }
    PATIENT {
        uuid id PK
        uuid user_id FK, UK
        date date_of_birth "nullable"
        varchar gender
        varchar blood_group
        text address
        varchar emergency_contact_name
        varchar emergency_contact_number
        timestamptz created_at
        timestamptz updated_at
    }
    DOCTOR {
        uuid id PK
        uuid user_id FK, UK
        uuid department_id FK
        varchar specialization
        varchar qualification
        varchar registration_number UK
        smallint years_of_experience
        numeric consultation_fee
        boolean is_available
        timestamptz created_at
        timestamptz updated_at
    }
    AVAILABILITY_SLOT {
        uuid id PK
        uuid doctor_id FK "no overlapping active slots"
        timestamptz start_time
        timestamptz end_time
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }
    APPOINTMENT {
        uuid id PK
        uuid patient_id FK
        uuid availability_slot_id FK "unique unless released"
        text reason_for_visit
        varchar status
        timestamptz booked_at
        timestamptz cancelled_at "nullable"
        text cancellation_reason
        timestamptz updated_at
    }
    QUEUE_ENTRY {
        uuid id PK
        uuid appointment_id FK, UK
        uuid doctor_id FK "unique with date and token"
        date queue_date
        integer token_number
        varchar status
        timestamptz checked_in_at
        timestamptz consultation_started_at "nullable"
        timestamptz consultation_completed_at "nullable"
        timestamptz created_at
        timestamptz updated_at
    }
    MEDICAL_RECORD {
        uuid id PK
        uuid appointment_id FK, UK
        text symptoms
        text clinical_notes
        text diagnosis
        text treatment_plan
        date follow_up_date "nullable"
        timestamptz created_at
        timestamptz updated_at
    }
    PRESCRIPTION {
        uuid id PK
        uuid medical_record_id FK
        varchar medication_name
        varchar dosage
        varchar frequency
        varchar duration
        text instructions
        timestamptz created_at
        timestamptz updated_at
    }
    AI_SUMMARY {
        uuid id PK
        uuid medical_record_id FK
        text summary_text
        varchar model_name
        varchar status
        uuid reviewed_by_id FK "nullable"
        timestamptz reviewed_at "nullable"
        jsonb sections
        jsonb observations
        jsonb steps
        varchar source_fingerprint
        timestamptz claimed_at "nullable"
        smallint run_count
        timestamptz generated_at "nullable"
        varchar failure_code
        timestamptz created_at
        timestamptz updated_at
    }
    NOTIFICATION {
        uuid id PK
        uuid user_id FK
        uuid appointment_id FK "nullable"
        varchar notification_type
        varchar title
        text message
        boolean is_read
        timestamptz read_at "nullable"
        timestamptz created_at
        varchar event_key "nullable"
        varchar email_status
        timestamptz email_claimed_at "nullable"
    }
```

The diagram cannot show one important rule: an availability slot may have many appointments, but only one that has not been released. See [preventing double booking](#preventing-double-booking).

## Conventions

- Every model has a UUID primary key named `id`.
- Datetimes are stored in UTC and shown in Asia/Kolkata.
- Optional text is stored as an empty string. Optional dates and foreign keys are `NULL`.
- Roles and statuses use Django `TextChoices` and are stored as readable text.
- Table names are Django's defaults, such as `clinics_clinic`.

## Models

| Model | App | Purpose | Important fields |
|---|---|---|---|
| User | `accounts` | Login account for every person | `role`, `phone_number`, `clinic` |
| Patient | `accounts` | Patient profile, not tied to any clinic | `user`, demographics, emergency contact |
| Clinic | `clinics` | A branch of the chain | `branch_code`, `is_active` |
| Department | `clinics` | A department in one clinic | `clinic`, `name` |
| Doctor | `doctors` | Doctor profile. Its clinic is `department.clinic`. | `user`, `department`, `registration_number`, `consultation_fee` |
| AvailabilitySlot | `doctors` | A time range in which a doctor can be booked | `doctor`, `start_time`, `end_time`, `is_active` |
| Appointment | `appointments` | A patient's booking of a slot, including cancelled ones | `patient`, `availability_slot`, `status`, `cancelled_at` |
| QueueEntry | `appointments` | A checked-in appointment's place in the doctor's daily queue | `appointment`, `doctor`, `queue_date`, `token_number` |
| MedicalRecord | `medical_records` | The doctor's notes for one appointment | `clinical_notes`, `diagnosis`, `treatment_plan` |
| Prescription | `medical_records` | One prescribed medication | `medical_record`, `medication_name`, `dosage` |
| AISummary | `ai_assistant` | One generated summary and its review. Never changes the clinical notes. | `medical_record`, `status`, `sections`, `summary_text`, `source_fingerprint`, `reviewed_by` |
| Notification | `notifications` | A message for one user | `user`, `appointment`, `notification_type`, `is_read`, `event_key`, `email_status` |

### Status values

| Field | Values |
|---|---|
| `User.role` | `PATIENT`, `DOCTOR`, `RECEPTIONIST`, `ADMIN` |
| `Appointment.status` | `BOOKED`, `CONFIRMED`, `CHECKED_IN`, `IN_PROGRESS`, `COMPLETED`, `CANCELLED`, `NO_SHOW` |
| `QueueEntry.status` | `WAITING`, `CALLED`, `IN_CONSULTATION`, `COMPLETED`, `SKIPPED` |
| `AISummary.status` | `PENDING`, `GENERATED`, `APPROVED`, `REJECTED`, `FAILED` |
| `Notification.email_status` | `NONE`, `PENDING`, `SENT`, `FAILED`, `SKIPPED` |

## Relationships and deletion

| Foreign key | Cardinality | When the parent is deleted |
|---|---|---|
| `User.clinic` → Clinic | Many to zero or one | Blocked |
| `Department.clinic` → Clinic | Many to one | Blocked |
| `Patient.user` → User | One to one | Blocked |
| `Doctor.user` → User | One to one | Blocked |
| `Doctor.department` → Department | Many to one | Blocked |
| `AvailabilitySlot.doctor` → Doctor | Many to one | Blocked |
| `Appointment.patient` → Patient | Many to one | Blocked |
| `Appointment.availability_slot` → AvailabilitySlot | Many to one | Blocked |
| `QueueEntry.appointment` → Appointment | One to one | Blocked |
| `QueueEntry.doctor` → Doctor | Many to one | Blocked |
| `MedicalRecord.appointment` → Appointment | One to one | Blocked |
| `Prescription.medical_record` → MedicalRecord | Many to one | Blocked |
| `AISummary.medical_record` → MedicalRecord | Many to one | Blocked |
| `AISummary.reviewed_by` → Doctor | Many to zero or one | Blocked |
| `Notification.user` → User | Many to one | Notifications are deleted |
| `Notification.appointment` → Appointment | Many to zero or one | Link is cleared, notification is kept |

"Blocked" is Django's `PROTECT`. The PostgreSQL foreign keys also reject raw SQL deletes that would leave a dangling reference.

`PROTECT` guards a parent that still has children. It does not stop someone deleting a record that has none, such as a prescription. Django Admin therefore disables deletion for appointments, queue entries, medical records, prescriptions and AI summaries. The API deletes none of them, with one exception: the assigned doctor can remove a prescription before the consultation is completed.

Deactivate clinics, departments, slots and users with `is_active`, and doctors with `is_available`, instead of deleting them.

## Constraints

Foreign keys, one-to-one uniqueness and `NOT NULL` are also enforced by PostgreSQL.

| Model | Constraint | Rule |
|---|---|---|
| User | `user_clinic_only_for_receptionists` | Receptionists have a clinic. All other roles have none. |
| Clinic | Unique column | `branch_code` is unique |
| Department | `department_unique_name_per_clinic` | A name is unique within a clinic and case-sensitive |
| Doctor | Unique column | `registration_number` is unique |
| Doctor | `doctor_consultation_fee_not_negative` | Fee is zero or more |
| AvailabilitySlot | `slot_end_after_start` | `end_time` is after `start_time` |
| AvailabilitySlot | `slot_unique_per_doctor` | No identical slots for a doctor, active or not. Reactivate the existing one. |
| AvailabilitySlot | `slot_no_overlap_per_doctor` | Active slots for a doctor do not overlap |
| Appointment | `appointment_one_booking_per_slot` | One unreleased appointment per slot |
| Appointment | `appointment_cancelled_at_matches_status` | `cancelled_at` is set exactly when status is `CANCELLED` |
| QueueEntry | `queue_unique_token_per_doctor_day` | Token is unique per doctor and date |
| QueueEntry | `queue_token_at_least_one` | Tokens start at 1 |
| QueueEntry | `queue_started_at_matches_status` | Start time is set exactly when status is `IN_CONSULTATION` or `COMPLETED` |
| QueueEntry | `queue_completed_at_matches_status` | Completion time is set exactly when status is `COMPLETED` |
| QueueEntry | `queue_started_after_check_in` | Consultation does not start before check-in |
| QueueEntry | `queue_completed_after_start` | Consultation does not finish before it starts |
| AISummary | `ai_summary_review_matches_status` | Reviewer and review time are both set exactly when status is `APPROVED` or `REJECTED` |
| AISummary | `ai_summary_one_active_job_per_record` | One `PENDING` summary per record. Rows without a fingerprint are not limited. |
| Notification | `notification_read_at_matches_is_read` | `read_at` is set exactly when `is_read` is true |
| Notification | `notification_unique_event_per_user` | A user has each `event_key` once. Rows without a key are not limited. |

`Notification.event_key` prevents duplicate notifications and reminders. `email_status` and `email_claimed_at` make sure that only one worker sends each email. Rows created before these fields existed have no key and the status `NONE`, so they are never emailed. See [real-time updates and notifications](realtime-notifications.md#preventing-duplicates).

`AISummary.source_fingerprint` identifies the record's content when a summary was requested, so an outdated draft cannot be approved. It is blank for rows that the agent did not write. `claimed_at` and `run_count` make sure that one worker runs each job, at most twice. See the [Clinical Documentation Agent](clinical-documentation-agent.md#background-jobs).

### Preventing double booking

`appointment_one_booking_per_slot` is a partial unique index:

```sql
CREATE UNIQUE INDEX appointment_one_booking_per_slot
ON appointments_appointment (availability_slot_id)
WHERE NOT (status IN ('CANCELLED', 'NO_SHOW'));
```

Cancelled and no-show rows are outside the index, so they remain as history and the slot can be booked again. Every other status, including `COMPLETED`, keeps the slot occupied. If two requests book the same slot at the same moment, PostgreSQL accepts one and rejects the other.

### Preventing overlapping slots

`slot_no_overlap_per_doctor` is a PostgreSQL exclusion constraint. It rejects two active rows with the same doctor and overlapping time ranges. Ranges include the start and exclude the end, so 09:00–09:30 and 09:30–10:00 can both exist.

## Indexes

PostgreSQL indexes every primary key and unique constraint. Django indexes foreign keys by default. That default is switched off where another index already starts with the same column.

| Index | Purpose |
|---|---|
| `appointment_patient_booked_idx` (`patient`, `booked_at` descending) | A patient's appointment history, newest first |
| `notification_user_created_idx` (`user`, `created_at` descending) | A user's notifications, newest first |
| `slot_unique_per_doctor` | Also finds a doctor's slots by start time |
| `queue_unique_token_per_doctor_day` | Also lists a doctor's queue for a date in token order |
| `department_unique_name_per_clinic` | Also lists a clinic's departments |
| `slot_no_overlap_per_doctor` (GiST) | Backs the overlap constraint |
| Default foreign key indexes | `User.clinic`, `Doctor.department`, `Appointment.availability_slot`, `Prescription.medical_record`, `AISummary.medical_record`, `AISummary.reviewed_by`, `Notification.appointment` |

`Appointment.availability_slot` keeps its own index because the double-booking index leaves out cancelled and no-show rows.

## Where each rule is enforced

### By PostgreSQL

Everything under [Constraints](#constraints). These rules hold for every write, including raw SQL and simultaneous requests.

### By Django `clean()`

| Rule | Location |
|---|---|
| A patient profile belongs to a user with the Patient role | `Patient.clean()` |
| A doctor profile belongs to a user with the Doctor role | `Doctor.clean()` |
| A user's role cannot change away from their existing profile | `User.clean()` |
| A doctor with slots cannot move to another clinic | `Doctor.clean()` |
| A department whose doctors have slots cannot move to another clinic | `Department.clean()` |
| A queue entry's doctor matches the appointment's doctor | `QueueEntry.clean()` |

Django Admin runs these checks. `save()`, `create()`, `update()` and `bulk_create()` do **not**. Services and serializers must call `full_clean()` or apply the same rule. These checks also do not lock rows, so a service needs a transaction with row locks where simultaneous changes matter.

### By the booking services

These apply to the API only. Django Admin does not run them. See [appointment booking](appointment-booking.md).

- Reject bookings for past or inactive slots, or for unavailable doctors.
- Stop one patient booking overlapping appointments with different doctors.
- Allow only valid status changes for booking, confirming, cancelling and rescheduling.
- Stop a slot's times changing once it has appointments. No API changes a slot's doctor.

### By the patient care services

These also apply to the API only. See [patient care](patient-care.md).

- Allow only valid check-in, queue, consultation and no-show changes, and keep appointment and queue statuses in step.
- Set `queue_date` from the slot's date in Asia/Kolkata, and generate token numbers.
- Allow one called or in-consultation patient for each doctor and date.
- Change medical records and prescriptions only during the consultation. Prescriptions can be deleted only then.

### By the AI summary services

- Only the assigned doctor can generate, edit and review summaries.
- Only the newest generated draft can be edited or approved, and only while the record is unchanged.

### By future service code

- Enforce allowed status and role values. `TextChoices` is checked by `full_clean()`, not by PostgreSQL.

## Design decisions

**Doctors stay in one clinic.** An appointment's clinic is derived through its slot, doctor and department. Moving a doctor, or the doctor's whole department, would silently move past appointments to another clinic in reports. Both are rejected once the doctor has any slot. Moving between departments of the same clinic is allowed. If transfers are ever needed, record the department on each slot first.

**`QueueEntry.doctor` is stored twice on purpose.** The doctor is already reachable through the appointment, but a PostgreSQL unique constraint cannot span tables. Storing it on the queue entry lets the database guarantee unique tokens.

**Role is separate from Django permissions.** `role` describes a person's job in CareFlow. `is_staff` and `is_superuser` control Django Admin access. `createsuperuser` sets the role to `ADMIN`.

**Slots have no `is_booked` flag.** A slot is booked when it has an unreleased appointment. A separate flag could disagree with that.

**AI summaries are separate rows.** Regenerating adds a row, so earlier versions and their reviews are kept.

## Migrations and the btree_gist extension

The overlap constraint compares a UUID and a time range in one GiST index. PostgreSQL needs its bundled `btree_gist` extension for the UUID part. The migration `doctors.0001_enable_btree_gist` installs it, so no manual SQL is needed.

Since PostgreSQL 13, `btree_gist` is a trusted extension. The database owner can install it without being a superuser. A role that is neither needs the `CREATE` privilege on the database. The extension ships with PostgreSQL's contrib modules, which some Linux distributions package separately.

The migrations run in this order on an empty database:

| Order | Migration | Depends on |
|---|---|---|
| 1 | `accounts.0001_initial` | Django `auth` |
| 2 | `clinics.0001_initial` | None |
| 3 | `accounts.0002_roles_and_patient` | 1, 2 |
| 4 | `doctors.0001_enable_btree_gist` | None |
| 5 | `doctors.0002_doctor_and_availability_slot` | 1, 2, 4 |
| 6 | `appointments.0001_initial` | 3, 5 |
| 7 | `medical_records.0001_initial` | 6 |
| 8 | `ai_assistant.0001_initial` | 5, 7 |
| 9 | `notifications.0001_initial` | 1, 6 |
| 10 | `notifications.0002_event_key_and_email_status` | 9 |

Migrations without a dependency between them may run in a different order.
