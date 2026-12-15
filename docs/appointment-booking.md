# CareFlow appointment booking

How patients find doctors and book, how doctors manage their availability, and how the system stays correct when many people act at once.

## Endpoints

All of them are under `/api/` and need an access token. Request and response details are in Swagger at `/api/docs/`.

**Discovery: every role**

| Method | Endpoint | Returns |
|---|---|---|
| GET | `clinics/`, `clinics/{id}/` | Active clinics |
| GET | `clinics/{id}/departments/` | A clinic's active departments |
| GET | `departments/{id}/doctors/` | A department's doctors |
| GET | `doctors/`, `doctors/{id}/` | Doctors. Filters: `clinic`, `department`, `specialization`, `is_available`, `search` |
| GET | `doctors/{id}/availability/` | Free slots. Filters: `date_from`, `date_to` |

**Availability: doctors, own slots only**

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `availability-slots/` | List, from today by default. Filters: `date_from`, `date_to`, `is_active`, `is_booked` |
| POST | `availability-slots/` | Create one slot |
| POST | `availability-slots/bulk/` | Create slots for a date range |
| PATCH | `availability-slots/{id}/` | Change the times |
| POST | `availability-slots/{id}/deactivate/`, `.../reactivate/` | Withdraw or restore a slot |

**Appointments**

| Method | Endpoint | Who |
|---|---|---|
| GET | `appointments/`, `appointments/{id}/` | Everyone, within their scope. Filters: `status`, `date_from`, `date_to`, `clinic`, `doctor` |
| POST | `appointments/` | Patients |
| POST | `appointments/{id}/confirm/` | Receptionists, Admins |
| POST | `appointments/{id}/cancel/` | Patients, receptionists, Admins |
| POST | `appointments/{id}/reschedule/` | Patients, receptionists, Admins |

Lists return 20 items per page, or up to 100 with `page_size`. Free slots are not paginated: they cover 7 days by default and 31 at most. Dates are in Asia/Kolkata.

## Availability

`Doctor.is_available` says whether a doctor accepts new bookings. It does not say whether a slot is free. When it is off, the doctor stays visible, has no free slots and keeps existing appointments.

A slot is free when it is active, has not started, belongs to a doctor who accepts bookings in an active department and clinic, and has no appointment occupying it.

**Creating slots**

- A slot lasts 10 to 120 minutes and starts in the future, at most 365 days ahead.
- Bulk creation takes a date range, daily sessions, a duration (30 minutes by default) and optional weekdays. It allows up to 31 days and 500 slots, and each session must divide evenly.
- Bulk creation saves every slot or none. An overlap or duplicate returns 409 and lists up to 20 conflicting slots. A past slot returns 400. Nothing is skipped silently.

**Changing slots**

| Action | Allowed when |
|---|---|
| Change times | Active, not started, and never booked, even by an appointment that was cancelled |
| Deactivate | Not started, with no active booking |
| Reactivate | Not started, and not overlapping an active slot |

An inactive slot still counts as a duplicate of the same time, so restore it with `reactivate` instead of creating it again. Slots are never deleted, and no API changes a slot's doctor.

## Appointment status

```mermaid
stateDiagram-v2
    [*] --> BOOKED
    BOOKED --> CONFIRMED: confirm
    BOOKED --> CANCELLED: cancel or reschedule
    CONFIRMED --> CANCELLED: cancel or reschedule
```

`ALLOWED_TRANSITIONS` in [services.py](../backend/apps/appointments/services.py) is the only definition. Any other change returns 409. Confirming, cancelling and rescheduling are also refused after the start time and after check-in. Check-in, consultations and no-shows are covered in [patient care](patient-care.md).

- **Confirming** again returns 200 and changes nothing.
- **Cancelling** keeps the appointment, records the time and reason, and frees the slot. Cancelling again returns 409.
- **Rescheduling** cancels the original and books another slot with the same doctor. The replacement keeps the visit reason and starts as `BOOKED`, so it needs confirming again. To change doctor, cancel and book again.
- **Reasons** are optional for patients and required for staff.

## Booking

```mermaid
sequenceDiagram
    participant P as Patient
    participant A as API
    participant D as PostgreSQL
    P->>A: POST /api/appointments/ (slot_id, reason)
    A->>D: BEGIN
    A->>D: Lock the patient row
    A->>D: Lock the slot row
    Note over A,D: Check again: account, slot, doctor,<br/>occupancy, the patient's other appointments
    alt Everything is valid
        A->>D: Insert the BOOKED appointment
        A->>D: COMMIT
        A-->>P: 201 Created
    else Taken or overlapping
        A->>D: ROLLBACK
        A-->>P: 409 Conflict
    end
```

| Status | Meaning |
|---|---|
| 400 | Invalid input, an unexpected field, or a slot that has started |
| 403 | Not a patient, or no patient profile |
| 404 | The slot is unknown, inactive, or its doctor is not accepting bookings |
| 409 | The slot is taken, or the patient has an overlapping appointment at any clinic |

## Transactions and locks

Each write is one transaction. Locks are always taken in this order, skipping any that are not needed:

**patient → appointment → doctor → slots, ordered by ID**

[Patient care](patient-care.md#transactions-and-locks) extends the same order.

Because the order never changes, two operations cannot each hold a lock the other is waiting for.

| Operation | Locks |
|---|---|
| Book | Patient, slot |
| Confirm | Appointment |
| Cancel | Appointment, slot |
| Reschedule | Patient, appointment, both slots |
| Create slots | Doctor |
| Edit, deactivate or reactivate a slot | Doctor, slot |

- **The slot lock** makes everything that changes a slot or its occupancy wait in turn: booking, cancelling, rescheduling, editing and deactivating.
- **The patient lock** stops one patient booking overlapping slots with different doctors. No database constraint covers this, so every new way to book must take it.
- **The doctor lock** makes changes to one doctor's schedule happen one at a time.
- **Confirming** does not lock the slot, because it does not change whether the slot is occupied and a booked slot's times cannot change. The appointment lock makes it wait for cancelling or rescheduling.
- **After locking**, the account, role, scope, status, slot and overlap are read again. Earlier checks may be out of date.

The locks are PostgreSQL row locks, so they work across any number of Django processes or servers.

**Constraints are the final protection.** `appointment_one_booking_per_slot`, `slot_no_overlap_per_doctor` and `slot_unique_per_doctor` still apply if a lock is missed. `atomic_or_conflict()` in [api.py](../backend/apps/api.py) turns those expected violations into a 409, outside the failed transaction. Any other database error is not hidden.

**Failed rescheduling changes nothing.** The cancellation and the new booking share a transaction, so if the new slot is unavailable, both are rolled back.

## Known limitations

- **Django Admin bypasses these services.** Direct edits skip the locks, the status rules and the patient overlap check. Database constraints still apply.
- **Rescheduling leaves no permanent link.** The response returns both appointment IDs, but the database does not connect the two appointments.
- **Fees are not stored with appointments.** The API shows the doctor's current fee, even for past visits.
- **There is no limit** on how many future appointments a patient can hold, and no notice period for cancelling.
- **Deactivating a doctor, department or clinic** hides its slots but does not cancel existing appointments. If it happens at the same moment as a booking, the booking may still succeed.
