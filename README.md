# SkillSphere

**A full-stack learning and project-collaboration platform** built with Django, Django REST Framework, Next.js, PostgreSQL, Redis, Celery, Elasticsearch, and Django Channels.

SkillSphere brings project publishing, discovery, collaboration, messaging, notifications, and personalized recommendations into one application. The backend is organized around bounded contexts and uses ports-and-adapters boundaries to keep core use cases testable independently of infrastructure.

> **Project status:** This repository is a development/portfolio project. It is not presented as a deployed production service. Review the current `main` branch and the open pull requests for the exact implementation and security-hardening status.

## Product capabilities

- **Accounts:** email/password registration and login, Google sign-in, JWT-based API authentication, and refresh-token cookies.
- **Project publishing:** upload projects, validate supported file formats and size, process uploads asynchronously, and manage project status.
- **Discovery:** search projects and users through Elasticsearch, including project tags.
- **Collaboration:** direct conversations, REST message history, and real-time messaging over WebSockets.
- **Notifications and activity:** in-app notifications, read state, email-task integration, and user activity history.
- **Analytics:** user dashboards and staff-only system analytics.
- **Recommendations:** explainable content-based project recommendations using tag and description similarity, with a popularity fallback for new users.

## Architecture

SkillSphere is structured as a modular monolith. Each Django app represents a business capability; the `users` context demonstrates the ports-and-adapters approach most explicitly.

```text
Frontend (Next.js / React / TypeScript)
        |
        | HTTP / REST                 WebSocket
        v                                v
Django REST API                    Django Channels
        |                                |
        +---------------+----------------+
                        |
              Application use cases
                        |
              Domain models and ports
                        |
          Infrastructure adapters / ORM
                        |
     PostgreSQL | Redis | Elasticsearch
                        |
                 Celery workers
```

Typical backend context layout:

```text
backend/apps/<context>/
  domain/             Entities, value objects, ports, domain rules
  application/        Use cases and application services
  infrastructure/     Django ORM, external services, adapters
  api/                DRF serializers, views, and URL routing
```

Not every context necessarily has every directory; the structure is applied where it provides a useful boundary rather than as a rigid template.

### Main technology choices

| Layer | Technologies |
|---|---|
| Frontend | Next.js 14, React 18, TypeScript, Tailwind CSS |
| API | Python, Django 4.2, Django REST Framework |
| Authentication | SimpleJWT, HttpOnly refresh-token cookie, Google sign-in |
| Persistence | PostgreSQL |
| Cache and messaging | Redis, Django Channels |
| Background processing | Celery |
| Search | Elasticsearch |
| Deployment tooling | Docker Compose, Nginx, Daphne, ASGI |

## Local development

The simplest way to start the full stack is Docker Compose.

### Prerequisites

- Docker Engine
- Docker Compose plugin

### Start the application

```bash
# Backend environment
cp backend/.env.example backend/.env

# Frontend environment
cp frontend/.env.example frontend/.env.local

# Set a strong local DJANGO_SECRET_KEY and the required database/
# service values in backend/.env before starting.
docker compose up --build
```

Default local endpoints:

| Service | Address |
|---|---|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| Django admin | http://localhost:8000/admin |

The backend entrypoint applies migrations and can create a superuser when the corresponding `DJANGO_SUPERUSER_*` environment variables are configured.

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

The backend requires its configured PostgreSQL/Redis services for the full feature set. Elasticsearch is required for live search functionality.

## Testing

Backend tests:

```bash
cd backend
pytest
```

The complete integration suite may require PostgreSQL and Redis. Use the same service URLs configured for the local Docker Compose environment. Search business logic includes tests against fake port implementations; those tests do not replace a smoke test of a running Elasticsearch service.

Frontend checks:

```bash
cd frontend
npm install
npm run lint
npm run build
```

## Security and engineering notes

Security-sensitive behavior should be evaluated against the exact branch being reviewed. The repository has an active hardening effort covering refresh-token rotation, OAuth identity handling, private project downloads, WebSocket credentials, CSRF, rate limiting, chat authorization, and upload lifecycle handling.

The corresponding changes are being reviewed in separate pull requests rather than being described as already merged into `main`. See the [open pull requests](https://github.com/AmirrezaBakhshi/skillsphere/pulls) for implementation details and CI results.

A few important scope distinctions:

- File signature checks identify supported formats; they are not malware scanning.
- Application-level throttling is not a substitute for reverse-proxy/WAF controls.
- A single-server Docker deployment is not evidence of horizontal scalability or operational production readiness.
- Content-based recommendations are explainable heuristics, not a trained machine-learning model.

## Repository structure

```text
.
├── backend/              Django project and domain applications
├── frontend/             Next.js application
├── nginx/                Reverse-proxy configuration
├── docker-compose.yml    Local development stack
└── docker-compose.prod.yml
```

## License

This project is distributed under the MIT License. See [LICENSE](LICENSE).
