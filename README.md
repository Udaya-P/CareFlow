# CareFlow

Multi-clinic management and AI-assisted patient care platform.

## Problem Statement

Clinic chains often manage bookings, waiting rooms, medical records and reporting in separate tools. CareFlow brings them together: patients book online, staff run live queues, doctors document visits with help from a local AI model, and managers see how every branch is performing.

## Getting Started

**Prerequisites:** Git, [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or Docker Engine with Compose) and, for the AI features only, [Ollama](https://ollama.com/download). On Windows, use Git Bash.

**1. Clone and configure**

```bash
git clone https://github.com/Udaya-P/CareFlow.git
cd CareFlow
cp .env.example .env

for name in DJANGO_SECRET_KEY JWT_SIGNING_KEY DB_PASSWORD; do
  sed -i.bak "s/^${name}=\$/${name}=$(openssl rand -hex 32)/" .env
done
rm .env.bak
```

The loop fills in the secret keys and the database password. Open `.env` and choose three different passwords: `SEED_ADMIN_PASSWORD`, `SEED_STAFF_PASSWORD` and `SEED_PATIENT_PASSWORD`.

**2. Download the AI model** (optional, 4.4 GB)

Open Ollama, then run:

```bash
ollama pull mistral:7b
```

Everything else works without it. On Linux, Ollama needs [one extra setting](docs/setup.md#ollama-with-docker).

**3. Start**

```bash
docker compose up --build -d
```

Migrations run automatically.

**4. Add the clinics, staff and optional demo patients**

```bash
docker compose exec -e DJANGO_DEBUG=True backend python manage.py seed_initial --days 14
docker compose exec -e DJANGO_DEBUG=True backend python manage.py seed_demo
```

The second command is optional. Both are safe to run again. Run the first one again later to add new appointment dates.

**5. Log in** at http://localhost:8080

| Role | Username | Password in `.env` |
|---|---|---|
| Admin | `careflow_admin` | `SEED_ADMIN_PASSWORD` |
| Doctor | `dr.karan.malhotra` | `SEED_STAFF_PASSWORD` |
| Receptionist | `reception.whitefield` | `SEED_STAFF_PASSWORD` |
| Patient | `demo.asha.verma` | `SEED_PATIENT_PASSWORD` |

**Stop and restart** (your data is kept)

```bash
docker compose down
docker compose up -d
```

## Application Links

| Page | URL |
|---|---|
| CareFlow | http://localhost:8080 |
| Swagger API documentation | http://localhost:8080/api/docs/ |
| Django Admin | http://localhost:8080/admin/ |
| Health check | http://localhost:8080/api/health/ |

## Tech Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS, Recharts |
| Backend | Python, Django, Django REST Framework, Daphne |
| Database | PostgreSQL |
| Authentication | JWT |
| Real-time updates | Django Channels, WebSockets, Redis |
| Background tasks | Celery, Redis |
| AI | LangGraph, Ollama, Mistral 7B |
| Infrastructure | Docker Compose, NGINX |

## Features

- Multi-clinic management
- Role-based authentication and authorization
- Appointment booking with concurrency-safe slot allocation
- Real-time patient queues
- Medical records and prescriptions
- Notifications and appointment reminders
- AI-powered Clinical Documentation Agent with doctor review
- Doctor and admin analytics dashboards
- Dockerized application with NGINX
