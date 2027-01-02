# ASTRA Background Ingestion Runtime

## Why this exists

Discovery ingestion is no longer intended to run only inside a browser-facing
HTTP request. NASA/ESA retrieval, normalization, persistence, retries and
operational status are executed by a separately operated worker runtime.

## Runtime responsibilities

- **API process:** serves browser HTTP requests and WebSockets. It does not own
  periodic ingestion execution.
- **Celery worker:** consumes the `scientific-ingestion` queue and executes
  `astra.discovery.sync`.
- **Celery Beat scheduler:** publishes a scheduled ingestion trigger every six
  hours (UTC). Run exactly one Beat scheduler for this deployment.
- **Redis:** transports task messages and Celery results. It is not the system
  of record for job history.
- **PostgreSQL:** stores durable `background_jobs` state, retry counts,
  deduplication keys, safe error codes, `data_sync_runs`, and normalized feed
  records.

## Application entrypoints

- API: existing ASGI entrypoint `app.main:app`.
- Worker: `celery -A app.worker.celery_app:celery_app worker -Q scientific-ingestion,control -l INFO`.
- Scheduler: `celery -A app.worker.celery_app:celery_app beat -l INFO`.
- Manual ingestion request: `python -m app.worker.enqueue`.

The worker and scheduler are separate long-running processes. They must not be
started inside FastAPI startup hooks or as ad-hoc background threads.

## Required production engineering

A production release must be reviewed by a human backend/platform engineer.
The engineer must design and validate:

1. Separate process lifecycle, deployment units and restart policy.
2. Private service networking between API, worker, scheduler, Redis and
   PostgreSQL; Redis must not be publicly exposed.
3. Secret injection and rotation for Redis, PostgreSQL and external providers.
4. Database migration ordering and rollback/forward-repair strategy.
5. Worker concurrency, memory/CPU limits, queue depth alerts and retry policy.
6. Single-scheduler ownership, duplicate prevention and disaster recovery.
7. Health checks for API, queue connectivity, worker liveness and scheduler
   heartbeat.
8. TLS, DNS, domain routing, CORS, cookie scope and WebSocket proxy behavior.
9. Staging validation with real PostgreSQL/Redis and a production rollback plan.

This change deliberately contains **no Dockerfile, Compose file, Kubernetes
manifest, CI/CD deployment pipeline, hosting configuration or DNS change**.
Those are to be designed and implemented by the human engineer after reviewing
the actual hosting provider, domain registrar, security requirements and
operational budget.

## Important reliability boundary

PostgreSQL job creation commits before Redis dispatch. If broker dispatch fails,
the job remains visible with `broker_dispatch_failed` for operator reconciliation.
This is deliberately observable rather than silently discarded. A future
transactional outbox/dispatcher can close this dual-write window after production
load and recovery requirements are measured.

Celery delivery is at-least-once. The persistence layer uses source/external-ID
upserts; operators must retain that idempotency when extending ingestion.
The scheduler must run as a single active instance. The scheduled dedupe key
protects duplicate triggers within the same UTC hour window.

## Not a deployment lock

These are real runtime dependencies and operational responsibilities, not a
cryptographic barrier. A person with unrestricted source and hosting access
could alter or bypass any repository-level deployment convention. The official
production release should therefore be protected by separate production
credentials, named human approvals and least-privilege access outside this repo.
