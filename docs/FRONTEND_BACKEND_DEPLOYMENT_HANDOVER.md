# ASTRA frontend/backend deployment handover

## Target architecture

ASTRA is deployed as two independently operated applications:

- **Frontend (Vercel):** static HTML, CSS, browser JavaScript, images and other public assets only.
- **Backend (separate hosting account/provider):** FastAPI application, AI orchestration/inference integrations, authentication, discovery/event APIs, account APIs and WebSocket endpoint.
- **Database (separate managed PostgreSQL service):** persistent user, discovery, conversation, notification and knowledge-store data. The database must not be publicly reachable.

The frontend must remain useful as a public website while the backend is offline. AI, live feeds, authentication and account features must show a clear unavailable state until the separately hosted API is configured.

## Frontend deployment boundary

Vercel project Root Directory must be the **repository root** so that the root `vercel.json` static-only build boundary is applied. The only permitted build input is `frontend-claude/ASTRA_NASA_frontend/**/*`.

Expected frontend contents include `index.html`, `game.html`, `*.css`, `*.js` and browser assets. The frontend deployment must not contain:

- FastAPI/ASGI application code or Python runtime
- Python dependency installation or `requirements.txt`
- Vercel Functions, API routes, serverless handlers or background workers
- database drivers, migration commands, database credentials or AI provider secrets

Do not override the root `vercel.json` with dashboard build settings. It explicitly routes only the approved frontend directory through the `@vercel/static` builder and disables automatic Git deployments. The GitHub Actions guard validates these repository settings. Do not add serverless functions or backend build targets. Manual production deployment requires a reviewed release record and owner approval; see `docs/VERCEL_STATIC_ONLY_RELEASE_GATE.md` and `docs/PRODUCTION_ENGINEERING_REVIEW.md`.

**Release gate:** inspect the resulting Vercel deployment details/build output and confirm that it contains zero Serverless Functions/Lambdas and no Python build/runtime. A READY status alone is not proof of a static-only deployment.

## Backend connection contract

The browser API adapter reads an optional runtime setting:

`window.ASTRA_API_BASE`

When unset, the frontend must not make API or WebSocket requests to its own origin. The AI workspace, discovery feed, sky-event calendar and account page must explain that backend services are offline.

When the backend is deployed separately, configure `window.ASTRA_API_BASE` to the backend's HTTPS origin (for example, `https://api.example.com`; use the actual approved API hostname, not this example). The frontend deliberately rejects its own origin to prevent accidental reconnection to Vercel-hosted backend routes.

Before enabling the setting, the backend engineer must configure:

1. HTTPS and a valid certificate.
2. Exact CORS allowlist for the production frontend origins, including `https://www.astrax.pk` and the approved apex behavior where needed. Do not use wildcard origins with credentials.
3. Credentialed CORS only where required; explicit allowed methods and headers, including the CSRF header.
4. Secure session cookie settings, CSRF validation, trusted-host/origin validation and appropriate SameSite policy for the chosen API hostname.
5. WebSocket origin validation and authentication on the backend.
6. Rate limiting, request-size limits, timeouts and structured error responses.
7. A health/readiness endpoint that does not disclose secrets or internal configuration.

If the API is hosted on a subdomain such as `api.astrax.pk`, verify cookie, CORS and CSRF behavior in real browsers. Do not assume that successful CORS preflight alone proves authentication works.

## Backend and database engineer checklist

### Application and infrastructure

- Review the current FastAPI application and all routers before selecting the host.
- Deploy the API as a persistent ASGI service with an appropriate process manager and health checks.
- Configure WebSocket support, graceful shutdown, concurrency limits and request timeouts.
- Keep AI provider keys, database credentials, signing/encryption keys and SMTP credentials in the backend host's secret manager only.
- Do not put backend secrets in frontend JavaScript, Vercel environment variables, public GitHub files or browser-delivered configuration. The current root `render.yaml` describes only a Python web service, explicitly sets `autoDeployTrigger: "off"`, and does not declare a database resource. This keeps commit pushes from automatically redeploying the API and keeps database provisioning out of that Blueprint; it does not prevent a Render account administrator from manually creating or deploying resources.
- Use separate development/staging and production environments.

### PostgreSQL

- Provision managed PostgreSQL with TLS and private/network-restricted access.
- Create a least-privilege application database role; do not run the application as a database superuser.
- Set the production database URL only in the backend secret manager.
- Review Alembic migrations before applying them. Take a verified backup before the first production migration.
- Run migrations as a controlled release step, not automatically from every application worker.
- Configure automated backups, point-in-time recovery where available, retention and a tested restore procedure.
- Confirm indexes, connection-pool sizing, transaction handling and database health monitoring.

### Security and operations

- Review authentication/session lifecycle, password reset and email verification delivery.
- Validate authorization on every account and private-data endpoint.
- Verify CSRF, CORS, cookie, WebSocket and origin protections from the production browser.
- Add centralized logs, error monitoring, uptime checks and alerts without logging credentials, tokens, passwords or sensitive user content.
- Document incident response, secret rotation, backup restoration and rollback procedures.
- Run dependency/security scans and tests before production release.

### Verification tests

- Frontend: homepage, navigation, game page, responsive layout, images, styles and static assets load with the backend shut down.
- Frontend isolation: browser Network panel shows no requests to same-origin `/auth`, `/chat`, `/discover`, `/events`, `/account` or `/ws` routes while `ASTRA_API_BASE` is unset.
- Vercel: deployment has no Serverless Functions/Lambdas and no Python build/runtime.
- Backend: health check, API tests, auth lifecycle, CSRF, CORS, WebSocket, rate limits and error handling pass.
- Database: migrations, read/write tests, backup and restore test pass.
- End-to-end: test the frontend against the separate staging API before enabling the production API origin.

## Ownership and responsibilities

- **ASTRA product/development team:** maintain the frontend and backend application code, API contracts, tests and feature behavior.
- **Infrastructure/deployment engineer (could be the father/user's hired engineer):** configure hosting, DNS, TLS, managed PostgreSQL, secrets, CI/CD, monitoring, backups, firewall/network policy and production release procedures. The engineer must review the repository and deployment plan before making production changes.
- **ASTRA owner:** retain control of production accounts and approve access, production changes, costs, domain cutovers and release decisions. Keep personal account credentials and MFA recovery methods private.

A deployment engineer should provide a written handover: architecture diagram, service inventory, environment-variable names (never secret values), DNS/TLS map, deployment runbook, migration/rollback runbook, backup/restore evidence, monitoring/alerting details and a list of remaining risks.

## Current migration status

This document defines the target architecture; it does not claim that the separate backend or PostgreSQL has already been deployed. The custom domain must not be moved until a static-only Vercel deployment has been built and verified. The old production deployment must remain available as a rollback target until the new frontend is tested.
