# ASTRA — Infrastructure & Backend Deployment Engineer Brief

## Engagement objective

We are looking for an experienced **Backend / Cloud Infrastructure (DevOps) Engineer** to review and configure ASTRA's production hosting architecture. ASTRA's product and application development are handled separately. The engagement is focused on safely deploying and operating the backend and database outside Vercel, while keeping Vercel dedicated to the static frontend.

This is a production system, not a tutorial deployment. The engineer must review the existing repository, identify gaps, propose the architecture and cost, obtain approval, implement it, test it and provide a handover.

## Target architecture

1. **Vercel:** public static frontend only (HTML, CSS, browser JavaScript and static assets).
2. **Backend host:** FastAPI/ASGI service, AI integration, authentication, discovery and event APIs, account APIs and WebSockets.
3. **Managed PostgreSQL:** private/restricted database for user accounts, saved items, conversations, notifications and knowledge data.
4. **External services:** AI model provider(s), email delivery and any required astronomy data providers, with credentials held only by the backend.

The engineer must not move the live domain or disable the current production deployment until a replacement frontend is verified and a rollback plan exists.

## Required experience

- Production deployment of Python FastAPI/ASGI applications.
- Linux server/container operations and process management.
- Managed PostgreSQL, connection pooling, TLS, backups and restore testing.
- DNS, custom domains, TLS certificates and HTTPS.
- CORS, secure cookies, CSRF, authentication, trusted origins and WebSocket security.
- Secrets management, least-privilege access and environment separation.
- CI/CD, release gates, migrations and rollback procedures.
- Monitoring, structured logs, error reporting, uptime checks and incident response.
- Ability to explain the architecture and train the ASTRA team to operate it.

Experience with AI application hosting and API integrations is useful, but the role is not to redesign ASTRA's AI features.

## Scope of work

### 1. Repository and architecture review
- Review the current FastAPI application, routers, WebSocket implementation, SQLAlchemy models and Alembic migrations.
- Identify missing production requirements, unresolved dependencies and security risks.
- Confirm which services must run continuously and which can be scheduled/background workers.
- Produce an architecture diagram and written hosting/cost proposal before making production changes.

### 2. Backend hosting
- Select a suitable hosting provider based on reliability, region, WebSocket support, operational complexity and monthly cost.
- Deploy FastAPI with HTTPS, health checks, restart policy, graceful shutdown and resource limits.
- Configure environment-specific secrets outside the frontend.
- Configure logging, monitoring, alerts and safe error responses.
- Confirm WebSocket connectivity and origin/session validation.

### 3. PostgreSQL
- Provision managed PostgreSQL with TLS and restricted network access.
- Configure application roles with least privilege.
- Review and run Alembic migrations in a controlled release.
- Configure backups, retention and point-in-time recovery where supported.
- Perform and document a restore test before launch.
- Verify connection pool limits, indexes and database health.

### 4. Security and integration
- Configure exact production CORS origins; no wildcard origins with credentials.
- Configure secure cookies, CSRF, password/session protections and trusted-host/origin checks.
- Verify auth, account-data authorization, WebSocket authentication and rate limits.
- Keep AI, email, encryption and database secrets exclusively in backend secret storage.
- Review dependency vulnerabilities, request limits and abuse protections.

### 5. Frontend separation and domain cutover
- Verify Vercel serves static assets only, with zero Serverless Functions/Lambdas and no Python runtime.
- Verify no same-origin backend routes are called when the separate API origin is unset.
- Configure the frontend to use the approved external API origin only after backend staging tests pass.
- Test browser CORS, cookies, CSRF and WebSockets against staging.
- Plan the custom-domain cutover and retain a rollback path to the previous deployment.

### 6. Handover and knowledge transfer
Provide:
- Architecture and data-flow diagrams.
- Service inventory, DNS/TLS map and hosting-region details.
- Environment-variable **names and purpose only** (never commit or email secret values).
- Deployment, migration, rollback and incident runbooks.
- Backup/restore evidence and monitoring/alert configuration.
- Monthly cost estimate and scaling assumptions.
- List of remaining risks and recommended next steps.
- A practical walkthrough with the ASTRA owner and family member responsible for infrastructure.

## Acceptance criteria

The engagement is complete only when all of the following are demonstrated:

- The public frontend works with the backend stopped.
- Vercel deployment is static-only and contains zero serverless functions and no Python runtime.
- FastAPI runs on the separate host and passes health, API, authentication and WebSocket tests.
- PostgreSQL is private/restricted, migrations are applied, and a restore test has succeeded.
- Production frontend-to-backend communication works over HTTPS with exact CORS, CSRF, cookie and WebSocket protections.
- No backend or AI secret is present in browser-delivered assets or Vercel frontend configuration.
- Monitoring, backups, alerts and rollback procedures are documented and tested.
- The ASTRA team can understand and perform routine deployments using the handover documentation.

## Access and working rules

- Start with read-only repository and hosting access.
- Do not ask the owner to send passwords, API keys or private keys through chat or email.
- Use individual accounts and least-privilege access; enable MFA.
- Do not make unapproved DNS, production, billing or data migrations.
- Do not merge or deploy unreviewed application changes.
- Record all production changes and provide a rollback plan before each high-impact change.
- The engineer must explain decisions in plain language and transfer operational knowledge rather than creating an undocumented dependency on themselves.

## Questions to ask a candidate

1. Show an example of a FastAPI service you deployed and operated in production.
2. How would you host FastAPI, PostgreSQL and WebSockets separately from a static Vercel frontend?
3. How will you protect sessions and CSRF when the frontend and API are on separate subdomains?
4. How do you run Alembic migrations safely and roll back an application release?
5. How do you back up PostgreSQL, and when did you last test restoring a backup?
6. What logs, metrics and alerts would you configure for ASTRA?
7. What would your monthly hosting cost estimate be, and what assumptions drive it?
8. What exact evidence will you provide to prove Vercel is static-only and backend secrets are not exposed?
9. How will you hand over the system so the ASTRA team can maintain it without depending on you?

## Warning signs

Avoid candidates who:
- Promise to "just upload the project" without a written architecture.
- Put database URLs or AI keys in frontend JavaScript.
- Use wildcard CORS with credentialed requests.
- Expose PostgreSQL publicly without a clear security requirement.
- Run production migrations automatically in every application worker.
- Claim a successful build means production security and backups are complete.
- Want full permanent account access before defining scope, cost and deliverables.
- Refuse to document the system or explain it to the ASTRA team.
