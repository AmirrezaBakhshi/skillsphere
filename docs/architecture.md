# SkillSphere architecture notes

This document describes the main request and background-processing boundaries implemented in the repository. It is an engineering map, not a claim that the project is deployed or horizontally scaled in production.

## 1. Modular-monolith boundaries

The backend is organized into Django apps for users, projects, search, chat, notifications, activity, analytics, and recommendations.

Where the DDD/hexagonal structure is used:

- **Domain** contains entities, domain exceptions, and ports that describe required capabilities.
- **Application** contains use cases and coordinates domain behavior through ports.
- **Infrastructure** implements ports using Django ORM, Redis, Elasticsearch, storage, and Channels.
- **API** translates HTTP requests and responses into application-service calls.

A request generally follows this path:

```mermaid
flowchart LR
    Request["HTTP request"] --> View["DRF view"]
    View --> Service["Application service"]
    Service --> Domain["Domain rules"]
    Service --> Port["Repository / service port"]
    Port --> Adapter["Infrastructure adapter"]
    Adapter --> DB[("PostgreSQL / Redis / Elasticsearch")]
    Adapter --> Result["Domain result"]
    Result --> Service
    Service --> View
    View --> Response["HTTP response"]
```

The structure is intentionally pragmatic: not every app needs every layer or a separate abstraction for simple CRUD behavior.

## 2. Authentication and browser session restoration

The browser keeps the short-lived access token in the client-side auth store. The refresh token is held in an HttpOnly cookie. On application startup, the auth bootstrap attempts a refresh and then loads the current user profile before protected pages evaluate the session.

Unsafe cookie-authenticated requests obtain and send a CSRF token. Refresh attempts are coalesced in the frontend so React Strict Mode effect replay does not issue concurrent rotating refresh requests.

Google sign-in uses Google Identity Services in the browser and sends the returned ID token to the backend for verification. A local account's already-linked Google subject is not silently replaced.

## 3. Project upload and processing lifecycle

```mermaid
sequenceDiagram
    participant Browser
    participant API as Django API
    participant DB as PostgreSQL
    participant Storage as Django storage
    participant Worker as Celery worker
    participant Search as Elasticsearch

    Browser->>API: POST project upload
    API->>API: Validate size, declared type, binary signature
    API->>Storage: Save uploaded file
    API->>DB: Create project (pending)
    API-->>Browser: 201 Created
    API->>Worker: Queue processing task
    Worker->>DB: Set processing
    Worker->>Storage: Read file in chunks / compute checksum
    alt Processing succeeds
        Worker->>DB: Set ready
        Worker->>Search: Queue project indexing
    else Transient read failure
        Worker->>Worker: Retry while remaining processing
    else Retries exhausted
        Worker->>DB: Set rejected
        Worker->>DB: Queue failure notification
    end
```

The upload signature checks identify supported file formats; they do not scan for malware. Downloads are available only to the owner and only after the project reaches `ready`. The API opens files through Django's storage abstraction, streams them as attachments, and applies private/no-store and `nosniff` headers.

Project deletion schedules storage-object deletion with `transaction.on_commit`. This prevents a database rollback from deleting a file belonging to a record that still exists.

## 4. WebSocket chat authentication and delivery

The browser first requests a short-lived, single-use WebSocket ticket through the authenticated REST API. The ticket is then consumed during the WebSocket handshake. A reusable JWT is not placed in the WebSocket URL.

```mermaid
sequenceDiagram
    participant Browser
    participant API as Django REST API
    participant Redis
    participant WS as Channels consumer
    participant DB as PostgreSQL

    Browser->>API: POST /chat/ws-ticket/
    API->>Redis: Store one-time ticket
    API-->>Browser: Ticket (30-second lifetime)
    Browser->>WS: Connect with ticket
    WS->>Redis: Consume ticket once
    WS->>DB: Verify conversation membership
    WS-->>Browser: Accept or reject connection
    Browser->>WS: Send message
    WS->>Redis: Consume per-user rate-limit slot
    WS->>DB: Validate and persist message
    WS-->>Browser: Broadcast via channel group
```

REST and WebSocket message sends share a Redis-backed per-user rate limit. Conversation creation locks both participant rows in deterministic order to prevent opposite-direction concurrent requests from creating duplicate direct conversations. The row-locking guarantee relies on PostgreSQL semantics.

## 5. Search indexing and reconciliation

Project and user indexing is asynchronous. Search adapters translate domain documents into Elasticsearch documents. The reconciliation management command scans indexed IDs in bounded batches and asks PostgreSQL which IDs remain eligible:

- Projects must have `status="ready"`.
- Users must have `is_active=True`.

Stale documents are deleted in bulk batches. Use `python manage.py reconcile_search --dry-run` before running a destructive reconciliation. The command is a maintenance pass; it is not a continuous consistency mechanism.

## 6. Shared infrastructure boundaries

| Component | Responsibility |
|---|---|
| PostgreSQL | Source of truth for users, projects, conversations, messages, notifications, and related records |
| Redis DB 0 | Celery broker/results and Channels layer (through the configured Redis URL) |
| Redis DB 1 | Shared API/message throttling cache (through `API_CACHE_URL`) |
| Elasticsearch | Search projections for eligible projects and users |
| Django storage | Project-file persistence and streaming, with local or remote storage backends |
| Celery | Upload processing, indexing/deletion tasks, notifications, and other asynchronous work |

## 7. Operational boundaries

- A Docker Compose configuration is supplied for local development and a production-oriented overlay is present, but no production deployment is claimed.
- Rate limits protect application endpoints from routine abuse; they do not replace edge-level DDoS controls.
- Upload signature validation is not malware scanning.
- Search reconciliation is batch maintenance and may observe concurrent source/index changes during a run.
- Live Google OAuth requires valid provider credentials and browser-level configuration; CI does not prove a real OAuth round trip.
