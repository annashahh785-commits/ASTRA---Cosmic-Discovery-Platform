# ASTRA containerized backend operations

## Architecture boundary

- Vercel is reserved for the static browser frontend.
- The FastAPI application is built into the repository's Docker image and runs as a long-lived container on an approved container host.
- PostgreSQL is a separately managed persistent database. Production database credentials are injected at runtime and are never baked into the image.
- AI provider credentials remain server-side environment secrets.
- WebSocket connections terminate at the FastAPI service and require a host/load balancer that supports WebSocket upgrades and suitable connection timeouts.

Docker is the supported packaging and runtime contract for the official backend. This is an engineering and release policy, not a cryptographic barrier: a person with source code and unrestricted hosting credentials can still create an alternate deployment.

## Local development

1. Install Docker Desktop (or Docker Engine with the Compose plugin).
2. Copy `.env.example` to `.env` and set a strong local-only PostgreSQL password.
3. Add a development AI provider token only if testing AI-backed endpoints.
4. Build and start the API and database:

   ```bash
   docker compose up --build -d
   ```

5. Check `http://localhost:8000/health`.
6. Apply schema migrations explicitly when needed:

   ```bash
   docker compose --profile ops run --rm migrate
   ```

7. Inspect logs with `docker compose logs -f api`; stop the stack with `docker compose down`.

The Compose database volume is for local development only. `docker compose down -v` permanently deletes that local database volume.

## Production release requirements

A production release is blocked until all of the following are demonstrated:

- Build an immutable, versioned Docker image from a reviewed commit.
- Scan the image and dependencies; resolve critical/high findings or record an approved exception.
- Run unit, integration, API, authentication, authorization, and WebSocket tests.
- Run the container as a non-root user with a read-only filesystem where compatible, dropped Linux capabilities, resource limits, and no privileged mode.
- Inject secrets through the host's secret manager; never commit `.env`, provider tokens, database URLs, or credentials.
- Use a managed PostgreSQL service with private networking/allowlists, TLS, least-privilege database roles, automated backups, and a tested restore procedure.
- Apply Alembic migrations as a separate, reviewed release step; do not silently migrate the production database during API container startup.
- Configure HTTPS, trusted proxy headers, CORS, WebSocket upgrade support, request/connection limits, and appropriate idle timeouts.
- Configure liveness/readiness checks, structured logs, metrics, alerts, and an incident/rollback runbook.
- Deploy to staging first, run smoke and acceptance tests, then require an authorized production approver.
- Pin the deployed image by immutable digest and retain the previous known-good image for rollback.

## Release ownership

The production hosting account, container registry, database, DNS, and secret manager should be controlled by the production owner. Developers should receive named, least-privilege access. A release approver must verify the image digest, migration plan, backup status, health checks, and rollback target before production promotion.

Repository checks and Docker files do not enforce cloud IAM. Anyone with unrestricted owner/admin access to the hosting account can bypass the repository's intended release process or deploy a separate copy. Keep account ownership and production approvals separate from ordinary source-code access.
