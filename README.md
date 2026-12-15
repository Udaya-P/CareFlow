# CareFlow

A scalable multi-clinic management and AI-assisted patient care platform for a clinic chain with four branches.

## Problem statement

Clinic chains often run each branch on separate tools. Patients struggle to find and change appointments, two people can be booked into the same slot, waiting times are unclear, and medical history is scattered between branches. CareFlow brings booking, queues, consultations and records for every branch into one system.

## Current status

**Phase 1: project setup**

- A Django REST API connected to PostgreSQL, with a custom user model
- A health check endpoint and Swagger documentation
- A React application connected to the API

**Phase 2: database models**

- 12 models covering accounts, clinics, doctors, appointments, queues, medical records, AI summaries and notifications
- PostgreSQL constraints that prevent double booking and overlapping doctor slots
- Django Admin for every model

See the [database schema](docs/database-schema.md) for the ER diagram, constraints and design decisions.

**Phase 3: seeding, authentication and access control**

- [x] Initial clinics, departments, staff and availability slots
- [x] Optional synthetic patient data
- [x] JWT registration, login and token refresh
- [x] Role-based access control foundation

**Phase 4: appointment booking**

- [x] Clinic, department and doctor discovery
- [x] Doctor availability management, including bulk slot creation
- [x] Appointment booking that is safe under concurrent requests
- [x] Confirmation, cancellation and rescheduling

**Phase 5: patient care**

- [x] Patient check-in and daily tokens
- [x] Daily queue for each doctor
- [x] Consultations, from start to completion
- [x] Medical records and prescriptions

**Phase 6: web application**

- [x] Responsive design system and shared components
- [x] Login, registration and protected routes for each role
- [x] Patient portal: booking, queue and medical records
- [x] Doctor portal: schedule, queue and consultations
- [x] Receptionist portal: appointments, check-in and queue
- [x] Admin portal: operations across every clinic

**Phase 7: real-time updates and notifications**

- [x] Live appointment and queue updates over WebSockets
- [x] Saved notifications with an unread count
- [x] Background emails and appointment reminders

**Phase 8: documentation agent and analytics**

- [x] Clinical Documentation Agent with a local Ollama model and LangGraph
- [x] Doctor review, editing and approval of every draft
- [x] Analytics for doctors and admins

The mobile application is not built yet.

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
| Frontend | React, TypeScript, Vite, Tailwind CSS, React Router, Axios, Recharts, Lucide icons |
| Backend | Python, Django 5.2 LTS, Django REST Framework, Simple JWT |
| Real time and background work | Redis, Django Channels, Daphne, Celery, Celery Beat |
| Local AI | Ollama with Mistral 7B, LangGraph, Pydantic |
| Database | PostgreSQL, accessed through the Django ORM |
| API documentation | drf-spectacular (OpenAPI and Swagger UI) |

Planned for later phases: React Native with Expo, Docker, NGINX, GitHub Actions, Kubernetes, Locust, Prometheus and Grafana.

## Repository structure

```text
careflow/
├── backend/
│   ├── apps/
│   │   ├── common.py          # Shared base model
│   │   ├── api.py             # Shared API helpers
│   │   ├── accounts/          # User and Patient
│   │   ├── clinics/           # Clinic and Department
│   │   ├── doctors/           # Doctor and AvailabilitySlot
│   │   ├── appointments/      # Appointment and QueueEntry
│   │   ├── medical_records/   # MedicalRecord and Prescription
│   │   ├── ai_assistant/      # AISummary and the documentation agent
│   │   ├── analytics/         # Statistics for doctors and admins
│   │   ├── notifications/     # Notification, emails and reminders
│   │   └── realtime/          # Events and WebSockets
│   ├── config/            # Settings, URLs, ASGI, Celery and health check
│   ├── manage.py
│   ├── requirements.txt
│   └── .env.example
├── docs/
│   ├── access-control.md
│   ├── analytics.md
│   ├── appointment-booking.md
│   ├── clinical-documentation-agent.md
│   ├── database-schema.md
│   ├── design-patterns.md
│   ├── frontend-architecture.md
│   ├── patient-care.md
│   └── realtime-notifications.md
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/    # Shared interface components
│   │   ├── context/       # Signed-in user and messages
│   │   ├── features/      # Screens shared by several roles
│   │   ├── hooks/
│   │   ├── pages/         # Public pages and one folder for each role
│   │   ├── routes/        # Route table and access rules
│   │   ├── services/      # Axios client, session and API calls
│   │   ├── types/
│   │   └── utils/
│   ├── tests/
│   ├── package.json
│   └── .env.example
└── README.md
```

## Prerequisites

- Python 3.12 or newer
- Node.js 22.22 or newer (an LTS release is recommended)
- PostgreSQL 17
- Redis 8
- [Ollama](https://ollama.com), only for the documentation agent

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

### 2. Redis

```bash
brew install redis
brew services start redis
redis-cli ping
```

The last command prints `PONG`. Homebrew's Redis accepts connections only from this computer.

### 3. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` to set `DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY` and `DB_PASSWORD`, then apply migrations:

```bash
python manage.py migrate
```

Migrations also install PostgreSQL's bundled `btree_gist` extension. `careflow_user` can do this because it owns the database.

To use Django Admin, create an account with `python manage.py createsuperuser`, or let [`seed_initial`](#initial-data) create one.

### 4. Frontend

```bash
cd frontend
npm ci
cp .env.example .env
```

### 5. Ollama (optional)

The documentation agent needs Ollama and about 6 GB of free memory. Install it from [ollama.com](https://ollama.com/download), open it, and download the model if `ollama list` does not show it:

```bash
ollama pull mistral:7b
```

Set `AI_ENABLED=True` in `backend/.env`. Everything else works without Ollama.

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

## Authentication

The API uses JSON Web Tokens (JWT). All four roles log in through the same endpoint. Only patients can register themselves. Django Admin keeps its own session login.

| Method | Endpoint | Send | Purpose |
|---|---|---|---|
| POST | `/api/auth/register/` | Account details | Create a patient account |
| POST | `/api/auth/login/` | Username and password | Get an access and a refresh token |
| POST | `/api/auth/token/refresh/` | Refresh token | Get a new token pair |
| POST | `/api/auth/logout/` | Refresh token | Revoke that refresh token |
| GET | `/api/auth/me/` | Access token | Get the current user and profile |
| POST | `/api/auth/change-password/` | Access token and passwords | Change the password |

Send the access token in a header: `Authorization: Bearer <access-token>`.

In Swagger, call the login endpoint, copy the `access` value, select **Authorize** and paste it without the word `Bearer`.

### Token lifecycle

| Token | Lifetime | Use |
|---|---|---|
| Access | 15 minutes | Sent with every request |
| Refresh | 7 days | Exchanged for a new pair |

- **Refresh:** each refresh token works once. Store the new one from every response.
- **Logout:** revokes the refresh token. An access token already issued keeps working until it expires. If you send an access token with the logout request, it must be valid and belong to the same user.
- **Password change:** every existing access and refresh token stops working at once, including when the password is changed in Django Admin. The user must log in again.
- **Deactivation:** inactive users cannot log in, and their tokens are rejected.

The user's role is not stored in the token. It is always read from the database.

### Token tables

Simple JWT's migrations add two tables. `OutstandingToken` records each refresh token and its user. `BlacklistedToken` marks the ones that are revoked. Remove expired rows from time to time:

```bash
python manage.py flushexpiredtokens
```

### Security limitations

- Refresh token rotation does not detect stolen token families. If a used token is sent again it is rejected, but newer tokens from the same login stay valid.
- Request limits are counted in each server process's memory and reset on restart. They are not complete protection against password guessing.
- Email addresses are checked for duplicates without regard to case, but the database does not enforce it. Two registrations at the same moment could share an email address.
- Registration tells the caller whether a username or email address is taken.
- `OutstandingToken` stores refresh tokens as text. Django Admin hides them, but anyone who can read the database can see them.
- There is no email verification or password reset yet.

## Access control

Logging in proves who a user is. Their role, and their link to a record, decide what they can do:

- **Patients** reach their own records.
- **Doctors** reach records from their own appointments, not everything in their clinic.
- **Receptionists** reach appointments and queues in their own clinic, and no clinical records.
- **Admins** reach appointments and queues in every clinic, and no clinical records.

The role is read from the database on every request. The application's Admin role is separate from Django superuser access.

The booking and patient care APIs use these permission classes and scoped querysets, and later APIs will too. See [access control](docs/access-control.md) for the permission matrix and the rules for new endpoints.

## Appointment booking

Patients browse clinics and doctors, find free slots and book them. Doctors manage their own availability. Receptionists confirm, cancel and reschedule within their clinic, and Admins can do so in every clinic.

PostgreSQL row locks and constraints make sure that a slot is booked only once and that a patient cannot hold two overlapping appointments, even when requests arrive together on different servers.

See [appointment booking](docs/appointment-booking.md) for the endpoints, status rules, locking and known limitations.

## Patient care

Receptionists check patients in, which gives each one a token in the doctor's daily queue. Doctors call patients, run the consultation, and write the medical record and prescriptions. Patients see their record once the consultation is completed, without the doctor's internal notes. Receptionists and Admins never see clinical data.

See [patient care](docs/patient-care.md) for the endpoints, queue rules, locking and known limitations.

## Web application

Each role has its own portal. After login, the app opens the right one:

| Role | Portal | Main tasks |
|---|---|---|
| Patient | `/patient` | Find a doctor, book, follow the queue, read records |
| Doctor | `/doctor` | Manage slots, call patients, run consultations |
| Receptionist | `/receptionist` | Confirm, check in and manage the clinic's queue |
| Admin | `/admin` | Oversee appointments and queues in every clinic |

The access token is kept in memory and the refresh token in `sessionStorage`. The backend enforces every permission, whatever the app shows.

See [frontend architecture](docs/frontend-architecture.md) for the routes, token handling, components and known limitations.

## Real-time updates and notifications

Changes to appointments and queues appear in every open portal within about a second. Patients and doctors also get saved notifications, and patients get emails and reminders 24 hours and 1 hour before a visit.

Every change still goes through the REST API. WebSockets only say that something changed, and contain no patient or clinical details. If Redis is down, bookings still work and the web application refreshes every 20 seconds instead.

**Emails are printed, not sent.** They appear in the Celery worker's terminal unless you configure SMTP and set `EMAIL_DELIVERY_ENABLED=True`.

See [real-time updates and notifications](docs/realtime-notifications.md) for security, reminders and failure handling, and [design patterns](docs/design-patterns.md) for the Observer, Factory, Strategy and Facade patterns behind it.

## Clinical Documentation Agent

A doctor can ask for a draft summary of their own medical record. An agent built with LangGraph checks the documentation, has a local Mistral model write the draft, and validates every statement against the record. The doctor then edits, approves or rejects it.

Drafts are visible only to that doctor. The record is never changed, and consultations do not depend on the agent. Clinical text stays on your computer. The model can make mistakes, and the checks do not prove medical correctness, so use it with fictional data only.

See [Clinical Documentation Agent](docs/clinical-documentation-agent.md) for the graph, safeguards and limitations.

## Analytics

Admins see visits, cancellations, waiting times and slot use for every clinic, with filters. Doctors see the same for their own visits. The numbers come directly from PostgreSQL. See [analytics](docs/analytics.md) for every definition.

## Environment variables

Real `.env` files are ignored by Git. Commit only `.env.example`.

**`backend/.env`**

| Variable | Purpose |
|---|---|
| `DJANGO_SECRET_KEY` | Signing key. The command to generate one is in `.env.example`. |
| `JWT_SIGNING_KEY` | Signs JSON Web Tokens. Use a different value from `DJANGO_SECRET_KEY`. Django does not start without it. |
| `DJANGO_DEBUG` | `True` for local development. Defaults to `False`. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hostnames Django will serve |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD` | PostgreSQL database and credentials |
| `DB_HOST`, `DB_PORT` | Default to `localhost` and `5432` |
| `CORS_ALLOWED_ORIGINS` | Comma-separated frontend origins allowed to call the API and open WebSockets |
| `CHANNEL_REDIS_URL`, `CELERY_BROKER_URL` | Redis for events (database 0) and background tasks (database 1) |
| `EMAIL_*`, `DEFAULT_FROM_EMAIL` | Email delivery. See [email settings](docs/realtime-notifications.md#email-settings). |
| `AI_*`, `OLLAMA_*` | Documentation agent. See [its settings](docs/clinical-documentation-agent.md#ollama-and-the-model). |
| `SEED_*` | Development accounts and data. See [Initial data](#initial-data) and [Demo data](#demo-data). |

**`frontend/.env`**

| Variable | Purpose |
|---|---|
| `VITE_API_BASE_URL` | Base URL of the API |

Every `VITE_` variable is included in the browser bundle, so never put a secret in one. Restart the development server after changing it.

## Running the application

PostgreSQL and Redis run in the background. Use four terminals for the rest, and a fifth for the documentation agent.

```bash
# Once: background services
brew services start postgresql@17
brew services start redis
```

```bash
# Terminal 1: REST API, Django Admin and WebSockets
cd backend
source .venv/bin/activate
python manage.py migrate
python manage.py runserver
```

```bash
# Terminal 2: web application
cd frontend
npm run dev
```

```bash
# Terminal 3: background tasks and printed emails
cd backend
source .venv/bin/activate
celery -A config worker --pool=threads --concurrency=4 --loglevel=INFO
```

```bash
# Terminal 4: reminder schedule. Run only one.
cd backend
source .venv/bin/activate
celery -A config beat --loglevel=INFO
```

```bash
# Terminal 5: documentation agent. Ollama must be running.
cd backend
source .venv/bin/activate
celery -A config worker -Q ai -n ai@%h --pool=threads --concurrency=1 --prefetch-multiplier=1 --loglevel=INFO
```

`--pool=threads` avoids crashes on macOS and is meant for local development. Workers do not reload themselves, so restart them after changing code.

To stop, press Ctrl+C once in each terminal and wait for the workers to finish their current task. The AI worker can take a few minutes. Then, if you want to stop the background services too:

```bash
brew services stop redis
brew services stop postgresql@17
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
npm test
npm run lint
npm run build
```
