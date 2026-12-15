# CareFlow

A scalable multi-clinic management and AI-assisted patient care platform for a clinic chain with four branches.

## Problem statement

Clinic chains often run each branch on separate tools. Patients struggle to find and change appointments, two people can be booked into the same slot, waiting times are unclear, and medical history is scattered between branches. CareFlow brings booking, queues, consultations and records for every branch into one system.

## Current status

**Phase 1: project setup**

- A Django REST API connected to PostgreSQL, with a custom user model
- A health check endpoint and Swagger documentation
- A React landing page that shows the backend connection status

**Phase 2: database models**

- 12 models covering accounts, clinics, doctors, appointments, queues, medical records, AI summaries and notifications
- PostgreSQL constraints that prevent double booking and overlapping doctor slots
- Django Admin for every model

See the [database schema](docs/database-schema.md) for the ER diagram, constraints and design decisions.

**Phase 3: seeding and authentication (in progress)**

- [x] Initial clinics, departments, staff and availability slots
- [x] Optional synthetic patient data
- [ ] JWT registration, login and token refresh
- [ ] Role-based access control

The features below do not have APIs or screens yet.

## Planned features

- Patient, Doctor, Receptionist and Admin roles
- Appointment booking, cancellation and rescheduling, safe under concurrent requests
- Real-time patient queues
- Medical records and prescriptions
- AI-assisted summaries of patient notes
- Automated appointment reminders
- Analytics for each clinic
- Web and mobile applications
- Horizontal scaling and fault tolerance

## Technology stack

| Area | Technology |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS, React Router, Axios |
| Backend | Python, Django 5.2 LTS, Django REST Framework |
| Database | PostgreSQL, accessed through the Django ORM |
| API documentation | drf-spectacular (OpenAPI and Swagger UI) |

Planned for later phases: Simple JWT, Redis, Celery, Django Channels, LLM integration, React Native with Expo, Docker, NGINX, GitHub Actions, Kubernetes, Locust, Prometheus and Grafana.

## Repository structure

```text
careflow/
├── backend/
│   ├── apps/
│   │   ├── common.py          # Shared base model
│   │   ├── accounts/          # User and Patient
│   │   ├── clinics/           # Clinic and Department
│   │   ├── doctors/           # Doctor and AvailabilitySlot
│   │   ├── appointments/      # Appointment and QueueEntry
│   │   ├── medical_records/   # MedicalRecord and Prescription
│   │   ├── ai_assistant/      # AISummary
│   │   └── notifications/     # Notification
│   ├── config/            # Settings, URLs, health check and its tests
│   ├── manage.py
│   ├── requirements.txt
│   └── .env.example
├── docs/
│   └── database-schema.md
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/      # Axios client and API calls
│   │   └── App.tsx        # Routes
│   ├── package.json
│   └── .env.example
└── README.md
```

## Prerequisites

- Python 3.12 or newer
- Node.js 22.22 or newer (an LTS release is recommended)
- PostgreSQL 17

Commands below are for macOS with Homebrew.

## Local setup

### 1. PostgreSQL

Start the server. It must be able to use port 5432, so stop anything else on that port first.

```bash
brew services start postgresql@17
pg_isready -h localhost -p 5432
```

Open a SQL prompt:

```bash
psql -h localhost -d postgres
```

Create the role and database, using your own password:

```sql
CREATE ROLE careflow_user WITH LOGIN CREATEDB PASSWORD 'your-password';
CREATE DATABASE careflow OWNER careflow_user;
```

`CREATEDB` lets Django create its temporary test database. It is for local development only.

### 2. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` to set `DJANGO_SECRET_KEY` and `DB_PASSWORD`, then apply migrations:

```bash
python manage.py migrate
```

Migrations also install PostgreSQL's bundled `btree_gist` extension. `careflow_user` can do this because it owns the database.

To use Django Admin, create an account with `python manage.py createsuperuser`, or let [`seed_initial`](#initial-data) create one.

### 3. Frontend

```bash
cd frontend
npm ci
cp .env.example .env
```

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

Usernames look like `dr.aarav.menon` and `reception.bellandur`. The full list is in [seed_data.py](backend/apps/clinics/seed_data.py). The administrator can open Django Admin. Doctors and receptionists cannot.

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

## Environment variables

Real `.env` files are ignored by Git. Commit only `.env.example`.

**`backend/.env`**

| Variable | Purpose |
|---|---|
| `DJANGO_SECRET_KEY` | Signing key. The command to generate one is in `.env.example`. |
| `DJANGO_DEBUG` | `True` for local development. Defaults to `False`. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hostnames Django will serve |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD` | PostgreSQL database and credentials |
| `DB_HOST`, `DB_PORT` | Default to `localhost` and `5432` |
| `CORS_ALLOWED_ORIGINS` | Comma-separated frontend origins allowed to call the API |
| `SEED_*` | Development accounts and data. See [Initial data](#initial-data) and [Demo data](#demo-data). |

**`frontend/.env`**

| Variable | Purpose |
|---|---|
| `VITE_API_BASE_URL` | Base URL of the API |

Every `VITE_` variable is included in the browser bundle, so never put a secret in one. Restart the development server after changing it.

## Running the application

Use two terminals.

```bash
# Terminal 1
cd backend
source .venv/bin/activate
python manage.py runserver
```

```bash
# Terminal 2
cd frontend
npm run dev
```

| Page | URL |
|---|---|
| Frontend | http://localhost:5173 |
| Health check | http://localhost:8000/api/health/ |
| Django Admin | http://localhost:8000/admin/ |
| Swagger UI | http://localhost:8000/api/docs/ |
| OpenAPI schema | http://localhost:8000/api/schema/ |

The health check returns 200 when the database is connected and 503 when it is not.

## Tests and checks

```bash
# In backend/, with the virtual environment active
python manage.py test

# In frontend/
npm run lint
npm run build
```
