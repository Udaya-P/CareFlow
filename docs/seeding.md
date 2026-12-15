# Seeding

These commands are for running without Docker. With Docker, set the same variables in the root `.env` and use the commands in the [README](../README.md).

## Initial data

`seed_initial` fills the database with fictional clinics and staff for local development. It creates no patients or appointments.

### 1. Set the credentials

Choose your own values in `backend/.env`. Both passwords are blank in `.env.example` on purpose.

| Variable | Purpose |
|---|---|
| `SEED_STAFF_PASSWORD` | Shared by every seeded doctor and receptionist |
| `SEED_ADMIN_USERNAME`, `SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD` | The administrator. Needed only when no active administrator exists. |

Passwords must pass Django's password checks, and the two must be different.

> **Development only.** All seeded staff share one password, so never use these accounts in production. The command refuses to run unless `DJANGO_DEBUG=True`.

### 2. Run the command

Run these in `backend/` with the virtual environment active:

```bash
python manage.py seed_initial            # 7 days of availability
python manage.py seed_initial --days 14  # 1 to 30 days
```

On an empty database it creates:

| Record | Count |
|---|---|
| Clinics | 4: Bellandur, Sarjapur, Whitefield and Koramangala |
| Departments | 12: General Medicine, Dermatology and Orthopedics in each clinic |
| Doctors | 24: two in each department |
| Receptionists | 4: one for each clinic |
| Administrators | 1 |
| User accounts in total | 29 |
| Availability slots | Up to 1,728 for 7 days |

Slots last 30 minutes and run Monday to Saturday, 09:00–12:00 and 14:00–17:00 in Asia/Kolkata. The window includes today. Slots that have already started are left out, so running it during a working day creates fewer.

Usernames look like `dr.aarav.menon` and `reception.bellandur`. The full list is in [seed_data.py](../backend/apps/clinics/seed_data.py). The administrator can open Django Admin. Doctors and receptionists cannot.

### Running it again

It is safe to run the command again. Existing records are counted but never changed, including passwords, fees and deactivated slots. Running it on a later day adds slots for the new dates and keeps the old ones. A new slot that would overlap a different active slot is skipped and reported. If anything fails, nothing is saved.

Changing `SEED_STAFF_PASSWORD` later does not change existing accounts. Use `python manage.py changepassword <username>` instead.

Deactivate a seeded department instead of renaming it. Departments are matched by name, so a renamed one would be created again.

### Check the data

Sign in at http://localhost:8000/admin/ as the administrator. Filter **Users** by role, **Doctors** by clinic, and **Availability slots** by clinic or start time.

## Demo data

`seed_demo` adds fictional patients and clinical records, so the application looks like a clinic chain that has been running for two months. It is optional.

| Command | Creates | When run again |
|---|---|---|
| `seed_initial` | Clinics, departments, staff and upcoming availability | Adds missing records and new dates |
| `seed_demo` | Patients, appointments, queues, medical records, AI summaries and notifications | Creates nothing |

### 1. Enable it

Run `seed_initial --days 14` first. Then set these in `backend/.env`:

| Variable | Purpose |
|---|---|
| `SEED_DEMO_ENABLED` | Must be `True` |
| `SEED_PATIENT_PASSWORD` | Shared by every demo patient. Choose a strong value that differs from the staff and admin passwords. |

> **Development only.** The command refuses to run unless `DJANGO_DEBUG=True`. Never use these accounts in production.

### 2. Run the command

```bash
python manage.py seed_demo
```

| Record | Count |
|---|---|
| Patient accounts and profiles | 50 |
| Appointments | 150: 60 completed, 30 booked, 25 confirmed, 15 cancelled, 10 no-show, 6 checked in and 4 in progress |
| Queue entries | 74 |
| Medical records | 50 |
| Prescriptions | 80 |
| AI summaries | 30 |
| Notifications | 200 |

It also creates the past availability slots that those visits need.

The checked-in and in-progress visits use the current slot, so they are created only during clinic hours: Monday to Saturday, 09:00–12:00 and 14:00–17:00 in Asia/Kolkata. At other times those 10 visits are created as completed instead, and the output says so.

A skipped queue entry belongs to a no-show appointment: the patient checked in but left before being seen.

### Recognising demo records

- Patient usernames start with `demo.`, such as `demo.asha.verma`.
- Visit reasons, clinical text and notification messages start with `[Synthetic demo]`.
- Medications are placeholders such as "Demo Medication A". They are not medical advice.
- AI summaries use the model name `synthetic-demo`. No AI service is called.
- Every demo record has a fixed ID generated from its type and number.

### Running it again

The demo dataset is created once. Later runs check for every expected record:

- **Complete:** the command reports the counts and creates nothing, even on a later date.
- **Incomplete:** it lists the missing records and stops with an error. It does not repair, change or delete anything.

Your edits to demo records are kept. Because records are never updated, the checked-in and in-progress visits stay that way after the day you create them.

### Check the data

In Django Admin, search **Users** for `demo.`, and filter **Appointments** by status or clinic, **Queue entries** by date, and **AI summaries** by status.
