# ASTRA Background Ingestion Runtime

## Runtime responsibilities

- **API process:** serves browser HTTP requests and WebSockets. It persists
  ingestion requests to PostgreSQL; it does not execute long-running ingestion.
- **Worker process:** independently polls PostgreSQL, atomically claims jobs,
  dispatches typed jobs for NASA/ESA discovery and Astrovents calendar ingestion, persists normalized content and records outcomes.
- **PostgreSQL:** acts as both the durable job ledger and the coordination
  mechanism. Row-level locks with `SKIP LOCKED` allow multiple workers to
  claim different jobs; expiring leases permit recovery after worker crashes.

## Application entrypoints

- API: existing ASGI entrypoint `app.main:app`.
- Worker: `python -m app.worker.run`.
- Manual ingestion enqueue: `python -m app.worker.enqueue`.

The worker is a separate long-running process. It must not be started inside
FastAPI startup hooks or as an ad-hoc background thread. Multiple worker
instances can run concurrently when the production PostgreSQL version supports
the locking semantics used here.

## Scheduling and delivery

The worker checks the current six-hour UTC window and inserts one scheduled
Discovery job using a unique deduplication key. The database uniqueness
constraint protects against duplicate scheduler ticks across worker instances.
Jobs are claimed with row-level locks and an expiring lease. If a worker dies,
another worker may reclaim the job after the lease expires.

Delivery is at-least-once. The ingestion persistence layer must remain
idempotent on provider/source identifiers. Failed jobs are retried with
exponential backoff up to five attempts; only safe error codes are persisted.

## Required production engineering

A human backend/platform engineer must review and validate:

1. Worker process supervision, restart policy and graceful shutdown.
2. PostgreSQL capacity, connection pooling, transaction duration and lock
   contention under concurrent worker load.
3. Lease duration, stale-job recovery, worker concurrency and duplicate
   processing behavior.
4. Migration ordering, backups, rollback/forward-repair and production data
   compatibility.
5. Secret injection and rotation for PostgreSQL and external data providers.
6. Worker health checks, heartbeat/queue-age monitoring, structured logs and
   alert thresholds.
7. TLS, DNS, domain routing, CORS, cookie scope and WebSocket proxy behavior.
8. Staging validation with realistic provider failures and a production rollback
   plan.

This implementation deliberately has **no external message broker, cache
service, Dockerfile, Compose file, Kubernetes manifest, CI/CD deployment
pipeline, hosting configuration or DNS change**. A human engineer must design
and implement the official production process/container architecture and
infrastructure after reviewing the actual hosting provider, domain registrar,
security requirements and operational budget.

## Automated verification

The pull-request checks include SQLite lifecycle tests plus a dedicated PostgreSQL 16 integration job. The PostgreSQL job applies the complete Alembic migration chain to a disposable database and verifies schema/index creation and concurrent worker claims. These checks do not replace staging load tests or provider-failure exercises.

## Reliability boundary

The job row is the source of truth. PostgreSQL row locks coordinate claiming;
worker leases support recovery after process loss. A process crash after
external data retrieval but before completion may cause the job to execute
again, so persistence must remain idempotent. The engineer should test crash
recovery and database failover behavior before production release.

## Not a deployment lock

These are real runtime and operational responsibilities, not a cryptographic
barrier. A person with unrestricted source and hosting access could alter or
bypass repository conventions. The official production release should use
separate production credentials, named human approvals and least-privilege
access outside this repository.
