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

To use Django Admin, create an account with `python manage.py createsuperuser`.

### 3. Frontend

```bash
cd frontend
npm ci
cp .env.example .env
```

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
