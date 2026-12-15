# CareFlow patient care

What happens on the day of a visit: check-in, the daily queue, the consultation, and the medical record. Booking is covered in [appointment booking](appointment-booking.md).

## Endpoints

All of them are under `/api/` and need an access token. Request and response details are in Swagger at `/api/docs/`.

| Method | Endpoint | Who |
|---|---|---|
| POST | `appointments/{id}/check-in/` | Receptionists, Admins |
| POST | `appointments/{id}/no-show/` | Receptionists, Admins |
| GET | `queue/`, `queue/{id}/` | Everyone, within their scope |
| POST | `queue/call-next/` | Doctors, receptionists, Admins |
| POST | `queue/{id}/call/`, `.../skip/`, `.../rejoin/` | Doctors, receptionists, Admins |
| POST | `queue/{id}/start-consultation/`, `.../complete-consultation/` | The assigned doctor |
| GET | `medical-records/`, `medical-records/{id}/` | The assigned doctor, the patient |
| POST, PATCH | `medical-records/`, `medical-records/{id}/` | The assigned doctor |
| GET | `medical-records/{id}/prescriptions/`, `prescriptions/{id}/` | The assigned doctor, the patient |
| POST | `medical-records/{id}/prescriptions/` | The assigned doctor |
| PATCH, DELETE | `prescriptions/{id}/` | The assigned doctor |

- The queue shows today by default. Filters: `date`, `doctor`, `clinic`, `department`, `status`.
- Medical record filters: `date_from`, `date_to`, `appointment`, `patient`.
- `call-next/` uses a doctor's own queue. Receptionists and Admins must send a `doctor` ID.

## The visit

The appointment and the queue entry each have a status, and every action keeps them in step.

| Action | Appointment | Queue entry |
|---|---|---|
| Check in | `BOOKED` or `CONFIRMED` → `CHECKED_IN` | Created as `WAITING` |
| Call | Stays `CHECKED_IN` | `WAITING` → `CALLED` |
| Skip | Stays `CHECKED_IN` | `WAITING` or `CALLED` → `SKIPPED` |
| Rejoin | Stays `CHECKED_IN` | `SKIPPED` → `WAITING` |
| Start consultation | `CHECKED_IN` → `IN_PROGRESS` | `CALLED` → `IN_CONSULTATION` |
| Complete consultation | `IN_PROGRESS` → `COMPLETED` | `IN_CONSULTATION` → `COMPLETED` |
| No-show | `BOOKED`, `CONFIRMED` or `CHECKED_IN` → `NO_SHOW` | `SKIPPED`, if there is an entry |

Any other change returns 409, including repeating an action. Appointment changes are defined in `ALLOWED_TRANSITIONS` in [services.py](../backend/apps/appointments/services.py), and queue changes in `QUEUE_TRANSITIONS` in [queue_services.py](../backend/apps/appointments/queue_services.py). An appointment cannot be cancelled or rescheduled after check-in.

Check-in, calling, skipping, rejoining and starting work only on the day of the visit, in Asia/Kolkata.

## Tokens

Each doctor's tokens start at 1 every day. Check-in gives the highest token issued so far plus one. Entries are never deleted, so a number is never used twice, even if its patient was skipped.

## Queue rules

- **Order:** lowest waiting token first. `call/` can choose another patient, for example in an emergency.
- **One patient at a time:** a doctor can have one patient called or in consultation for each date. The date matters: a consultation left open yesterday does not block today's queue.
- **Skipping** is temporary. The patient stays checked in and can rejoin the same day.
- **Rejoining** keeps the original token, so the patient is often next.
- **Patients ahead** counts lower waiting tokens plus anyone called or in consultation. It is shown only while waiting, and it can go up if a skipped patient rejoins.
- **No-show** is allowed from 15 minutes after the start time, whether or not the patient checked in. It is final. There is no latest date, so old visits can be closed.

Nothing happens automatically. Staff call each patient and record each no-show.

## Consultation and medical record

1. The doctor starts the consultation with the called patient.
2. While it is in progress, the doctor creates one medical record and adds any prescriptions.
3. The doctor completes the consultation. This needs a medical record. Prescriptions are optional.

After completion, the record and prescriptions cannot be created, changed or deleted through the API. An unfinished consultation can still be completed on a later day.

- **Clinical notes** are required. Symptoms, diagnosis, treatment plan and follow-up date are optional.
- **The follow-up date** must be after the appointment date and within two years of it.
- **Deleting a prescription** is possible only during the consultation, to remove one added by mistake. The patient cannot see it at that point. Medical records cannot be deleted.

### Who can read clinical data

| | Assigned doctor | Patient | Receptionist, Admin |
|---|---|---|---|
| When | Any time | After completion | Never |
| Symptoms, diagnosis, treatment plan, follow-up date, prescriptions | Yes | Yes | No |
| Clinical notes | Yes | **No** | No |

`medical_records_for()` and `prescriptions_for()` apply the completion rule, so lists and direct links behave the same.

## Transactions and locks

Each action is one transaction. A failure undoes all of it. The lock order from booking is extended:

**patient → appointment → doctor → slots → queue entry → medical record → prescription → AI summary**

| Operation | Locks |
|---|---|
| Check in, start, complete | Appointment, doctor |
| No-show | Appointment, doctor, slot |
| Call, call next, skip, rejoin | Doctor |
| Change a medical record or prescription | Appointment |

- **The doctor lock** protects that doctor's tokens and queue entries. The doctor's row always exists, so it works even before the first check-in of the day.
- **The appointment lock** protects the appointment's status and its clinical data. Completing takes it too, so a late edit waits and is then refused.
- **Calling takes no appointment lock.** It changes only the queue entry. It can trust the appointment's status because everything that moves an appointment out of `CHECKED_IN` also takes the doctor lock. Locking an appointment after the doctor would reverse the order and could deadlock.
- **Queue entries, medical records and prescriptions** are not locked separately, because the doctor or appointment lock already covers every change to them.
- **After locking**, the account, scope, status and date are read again.

The locks are PostgreSQL row locks, so they work across any number of servers. The constraints on one entry per appointment, one record per appointment and unique daily tokens remain the final protection.

## Known limitations

- **Completed records cannot be corrected** through the API. A future amendment feature should keep the original.
- **A check-in cannot be undone.** Mark the patient as a no-show instead.
- **Django Admin bypasses these services**, including the locks, status rules and clinical restrictions.
- **Live updates can be missed.** Clients load the queue again after reconnecting. See [real-time updates](realtime-notifications.md).
- **There is no audit history** of edits made during a consultation or of deleted prescriptions.
