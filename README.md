# SkillSphere

[![CI](https://github.com/AmirrezaBakhshi/skillsphere/actions/workflows/backend-tests.yml/badge.svg)](https://github.com/AmirrezaBakhshi/skillsphere/actions/workflows/backend-tests.yml)

**A full-stack learning, project-discovery, and collaboration platform** built with Django, Django REST Framework, Next.js, PostgreSQL, Redis, Celery, Elasticsearch, and Django Channels.

SkillSphere brings project publishing, discovery, collaboration, messaging, notifications, and personalized recommendations into one application. The backend is a modular monolith with domain-oriented application boundaries and ports-and-adapters patterns where they provide meaningful separation.

> **Project status:** SkillSphere is a development and portfolio project. It is not currently deployed as a public service. The claims below describe the implementation on `main`; they do not imply production operation, live OAuth credentials, or malware scanning.

## Product capabilities

- **Accounts:** email/password registration and login, Google sign-in, short-lived access tokens, and refresh-cookie session restoration.
- **Project publishing:** upload supported project files, validate size and file signatures, process uploads asynchronously, and track pending/processing/ready/rejected states.
- **Private downloads:** owner-authorized downloads are available only after processing succeeds.
- **Discovery:** search projects and users with Elasticsearch, including project tags and readiness filtering.
- **Collaboration:** direct conversations, paginated REST message history, and real-time messaging over WebSockets.
- **Notifications and activity:** in-app notifications with read state and bounded pagination, email-task integration, and user activity history.
- **Analytics:** user dashboards and staff-only system analytics.
- **Recommendations:** explainable content-based project recommendations using tag and description similarity, with a popularity fallback for new users.

## Architecture

SkillSphere is a **modular monolith**. Each Django app owns a business capability; application services coordinate use cases, domain types express business concepts, and infrastructure adapters handle Django ORM and external systems. The pattern is used where it provides a useful boundary rather than imposed identically on every app.

```mermaid
flowchart TB
    Browser["Next.js browser client"]
    API["Django REST API"]
    WS["Django Channels"]
    Apps["Application use cases"]
    Domain["Domain rules and ports"]
    Adapters["Django ORM and infrastructure adapters"]
    PG[("PostgreSQL")]
    Redis[("Redis")]
    ES[("Elasticsearch")]
    Celery["Celery workers"]

    Browser -->|HTTP / REST| API
    Browser -->|WebSocket with one-time ticket| WS
    API --> Apps
    WS --> Apps
    Apps --> Domain
    Apps --> Adapters
    Adapters --> PG
    API --> Redis
    WS --> Redis
    Celery --> Redis
    Celery --> Adapters
    Adapters --> ES
```

Typical backend context layout:

```text
backend/apps/<context>/
  domain/             Entities, exceptions, ports, domain rules
  application/        Use cases and application services
  infrastructure/     Django ORM, external services, adapters
  api/                DRF serializers, views, and URL routing
```

See [docs/architecture.md](docs/architecture.md) for request lifecycles, background processing, WebSocket authentication, and integration boundaries.

### Technology stack

| Layer | Technologies |
|---|---|
| Frontend | Next.js 14, React 18, TypeScript, Tailwind CSS |
| API | Python 3.12, Django 4.2, Django REST Framework |
| Authentication | SimpleJWT, HttpOnly refresh cookie, CSRF protection, Google Identity Services |
| Persistence | PostgreSQL 15 |
| Cache and messaging | Redis 7, Django Channels |
| Background processing | Celery |
| Search | Elasticsearch 7 |
| Local infrastructure | Docker Compose, Nginx, Daphne, ASGI |

## Security and engineering controls

The repository includes the following implemented safeguards:

- **Cookie authentication:** short-lived access tokens, rotating refresh tokens, CSRF validation for unsafe cookie-authenticated requests, and explicit trusted origins.
- **Google account linking:** an existing linked Google subject cannot be silently replaced; inactive accounts are rejected.
- **Shared rate limits:** Redis-backed limits for registration (5/hour/IP), password and Google login (10/minute/IP), refresh and logout (30/minute/IP), WebSocket ticket issuance (30/minute/user), and chat messages (20/minute/user).
- **WebSocket authentication:** the browser obtains a single-use ticket with a 30-second lifetime; reusable JWTs are not placed in WebSocket query strings.
- **Chat integrity:** PostgreSQL row locks are acquired in deterministic order to prevent duplicate direct conversations under concurrent requests. Recipient visibility and message-history cursors are validated.
- **Project files:** upload size is configurable (25 MB by default); supported formats are checked by binary signatures; downloads require ownership and a `ready` project state, use Django storage streams, and set private/no-store and `nosniff` headers.
- **Storage lifecycle:** deleted project files are removed only after the database transaction commits, so a rollback does not orphan a valid record without its file.
- **Background retries:** transient project-processing failures remain in `processing`; the project is marked `rejected` only after retries are exhausted.
- **Search consistency:** `reconcile_search` compares Elasticsearch documents with eligible PostgreSQL records using bounded batches.

Important scope distinctions:

- File-signature checks identify file formats; they are **not malware scanning** or content sanitization.
- Application-level throttling is an abuse-control layer, not a substitute for reverse-proxy/WAF controls.
- PostgreSQL row-locking behavior is relied on for concurrent direct-chat creation.
- Content-based recommendations are explainable heuristics, not a trained machine-learning model.
- Docker Compose configuration is included, but a production deployment and its operational controls have not been verified.

## Local development

### Prerequisites

- Docker Engine
- Docker Compose plugin

### Start the full stack

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local

# Replace the local Django secret and any credentials you intend to use.
docker compose up --build
```

Default local endpoints:

| Service | Address |
|---|---|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| Django admin | http://localhost:8000/admin |
| Elasticsearch | http://localhost:9200 |

For Google sign-in, configure the same OAuth client ID in `backend/.env` (`GOOGLE_OAUTH_CLIENT_ID`) and `frontend/.env.local` (`NEXT_PUBLIC_GOOGLE_OAUTH_CLIENT_ID`). Local cookie-authenticated requests use the exact frontend origin in `CSRF_TRUSTED_ORIGINS`. Shared API throttling uses `API_CACHE_URL`, separate from the Redis database used by Celery and Channels.

The backend entrypoint applies migrations. A local superuser can be created when the corresponding `DJANGO_SUPERUSER_*` environment variables are set.

### Run services individually

Backend:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py runserver
```

Frontend:

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

The full feature set requires PostgreSQL and Redis. Elasticsearch is required for live search and search-index reconciliation.

## Testing and maintenance

Backend:

```bash
cd backend
pytest
```

The integration suite uses PostgreSQL and Redis. GitHub Actions runs backend checks and frontend lint/build validation.

Frontend:

```bash
cd frontend
npm ci
npm run lint
npm run build
```

Search-index reconciliation (requires a reachable Elasticsearch service):

```bash
cd backend
python manage.py reconcile_search --dry-run
python manage.py reconcile_search
```

Run the command first with `--dry-run` to inspect stale-document counts. The command is a maintenance operation, not a continuous synchronization service.

## Repository structure

```text
.
├── .github/workflows/    CI configuration
├── backend/              Django project and domain applications
├── frontend/             Next.js application
├── nginx/                Reverse-proxy configuration
├── docker-compose.yml    Local development stack
└── docker-compose.prod.yml
```

## License

MIT. See [LICENSE](LICENSE).


## Product walkthrough

SkillSphere provides a reproducible local demo dataset and browser capture script. Screenshots are taken from the running Next.js application backed by the Django API; they are not static mockups.

### Run locally

1. Copy `backend/.env.example` to `backend/.env` and set a local-only `DJANGO_SECRET_KEY`, `DEBUG=True`, and `SKILLSPHERE_DEMO_PASSWORD` (at least 12 characters).
2. Start the stack: `docker compose up --build -d`.
3. Seed demo users, projects, notifications, activity, and a conversation: `docker compose exec -T backend python manage.py seed_demo_data`.
4. In `frontend/`, run `npm ci`, `npm install --no-save playwright@1.52.0`, and `npx playwright install chromium`.
5. Run `SKILLSPHERE_DEMO_PASSWORD="your-local-demo-password" node scripts/capture-demo.mjs`.

The capture script writes dashboard, projects, notifications, and messages screenshots to `docs/demo/screenshots/`. The demo seeder refuses to run unless Django `DEBUG=True`; never use its accounts or data in production.
