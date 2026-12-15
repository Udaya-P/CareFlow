# Setup

The [README](../README.md) covers the normal Docker setup. This page covers everything else.

## Docker details

| Service | Purpose |
|---|---|
| `nginx` | Serves React and forwards `/api/`, `/ws/` and `/admin/`. The only published port. |
| `backend` | Daphne: REST API, Django Admin and WebSockets |
| `migrate` | Applies migrations and collects static files at each start, then exits |
| `worker` | Notifications, emails and scheduled scans |
| `ai-worker` | Documentation agent, one draft at a time |
| `beat` | Reminder schedule |
| `postgres`, `redis` | Data and background jobs, kept in named volumes |

- The application listens only on this computer. Change the port with `APP_PORT`.
- Changing `DB_PASSWORD` later does not change the password of an existing database.
- Emails are printed in the worker's log: `docker compose logs worker`.
- This is a local setup without HTTPS, not a public deployment.

## Ollama with Docker

Ollama runs on the host, so it can use the GPU. The agent accepts only `localhost`, loopback addresses and `host.docker.internal`.

**macOS and Windows:** Docker Desktop reaches Ollama at its default address, `127.0.0.1:11434`. Keep that address. Ollama does not need to be opened to the network.

**Linux:** containers cannot reach the host's `127.0.0.1`. Make Ollama listen on Docker's bridge, which other computers cannot normally reach. Run `sudo systemctl edit ollama` and add:

```ini
[Service]
Environment="OLLAMA_HOST=172.17.0.1:11434"
```

Then run `sudo systemctl restart ollama`. Check the address with `ip addr show docker0`, and allow port 11434 from Docker if a firewall blocks it. Use `OLLAMA_HOST=172.17.0.1:11434 ollama pull mistral:7b` for `ollama` commands. Do not use `0.0.0.0`, which opens Ollama to your network.

## Copy a native database into Docker

Optional. This reads the native database without changing it. Use it **instead of** seeding, because the Docker database must be empty. Stop the native application first, then run these from the repository root:

Start only PostgreSQL, so that no tables exist yet:

```bash
docker compose up -d --wait postgres
```

Copy the data. The first command asks for the native database password:

```bash
pg_dump -h localhost -U careflow_user -d careflow -Fc --no-owner --no-privileges -f careflow.dump
docker compose exec -T postgres pg_restore -U careflow -d careflow --no-owner --exit-on-error --single-transaction < careflow.dump
```

Start everything, which also applies newer migrations to the copy. Then delete the export, because it contains patient records:

```bash
docker compose up --build -d
rm careflow.dump
```

Accounts keep their existing passwords.

If the Docker database already has tables, the restore stops without changing anything. `docker compose down -v` empties it first, but **permanently deletes all data in Docker's CareFlow volumes**. It does not touch the native database.

## Running without Docker

### Prerequisites

- Python 3.12 or newer
- Node.js 22.22 or newer (an LTS release is recommended)
- PostgreSQL 17
- Redis 8
- [Ollama](https://ollama.com), only for the documentation agent

Commands below are for macOS with Homebrew.

### Local setup

#### 1. PostgreSQL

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

#### 2. Redis

```bash
brew install redis
brew services start redis
redis-cli ping
```

The last command prints `PONG`. Homebrew's Redis accepts connections only from this computer.

#### 3. Backend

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

To use Django Admin, create an account with `python manage.py createsuperuser`, or let [`seed_initial`](seeding.md#initial-data) create one.

#### 4. Frontend

```bash
cd frontend
npm ci
cp .env.example .env
```

#### 5. Ollama (optional)

The documentation agent needs Ollama and about 6 GB of free memory. Install it from [ollama.com](https://ollama.com/download), open it, and download the model if `ollama list` does not show it:

```bash
ollama pull mistral:7b
```

Set `AI_ENABLED=True` in `backend/.env`. Everything else works without Ollama.

### Environment variables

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
| `EMAIL_*`, `DEFAULT_FROM_EMAIL` | Email delivery. See [email settings](realtime-notifications.md#email-settings). |
| `AI_*`, `OLLAMA_*` | Documentation agent. See [its settings](clinical-documentation-agent.md#ollama-and-the-model). |
| `SEED_*` | Development accounts and data. See [Initial data](seeding.md#initial-data) and [Demo data](seeding.md#demo-data). |

**`frontend/.env`**

| Variable | Purpose |
|---|---|
| `VITE_API_BASE_URL` | Base URL of the API |

Every `VITE_` variable is included in the browser bundle, so never put a secret in one. Restart the development server after changing it.

### Running the application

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

### Tests and checks

```bash
# In backend/, with the virtual environment active
python manage.py test

# In frontend/
npm test
npm run lint
npm run build
```
