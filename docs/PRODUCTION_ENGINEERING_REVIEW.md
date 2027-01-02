# ASTRA production engineering review and release approval

## Policy

ASTRA production is not a one-click Git-to-hosting release. The Vercel project is limited to static browser assets. The FastAPI backend, WebSocket service, AI integrations, workers and PostgreSQL database must be operated as separately managed services.

The repository disables automatic Vercel Git deployments through `git.deploymentEnabled: false`. A push or merge to GitHub must not, by itself, publish a new version to ASTRA's official Vercel project. Production deployment is a deliberate, manually authorized release after engineering review.

This policy does not make deployment impossible for a repository administrator or a Vercel account owner. Repository code cannot overrule a person who controls the hosting account. The effective control is separation of credentials and roles: GitHub access does not grant access to ASTRA's Vercel project, backend hosting account, database, DNS provider or production secrets.

## Required participants

- **ASTRA owner:** owns the product decision, controls production accounts and domains, reviews the release evidence, participates in the technical walkthrough and gives the final go/no-go approval.
- **Experienced software/infrastructure engineer:** reviews the application and architecture, validates the deployment plan, operates or supervises infrastructure changes, demonstrates the staging release and rollback, and signs the engineering review.
- **ASTRA developer:** maintains application code, APIs, database schema/migrations, tests and technical documentation. The owner should understand the implementation rather than treating AI-generated or engineer-generated changes as unexplained black boxes.

A person should not be treated as the release engineer merely because they can click Deploy. They must be able to explain the architecture, diagnose failures, protect data, operate the services and recover the application.

## Required engineering evidence

### 1. Architecture and service boundaries

- [ ] Current architecture diagram showing browser, frontend hosting, API, WebSocket endpoint, AI providers, background workers, vector/search services and database.
- [ ] Written request/data-flow description for sign-in, chat, retrieval, discovery feed and other data-bearing features.
- [ ] Service inventory identifying owner, purpose, hosting location, runtime, dependencies and network exposure.
- [ ] Explicit decision on which services are persistent processes and which are managed services.
- [ ] Capacity assumptions, expected traffic, provider limits and monthly cost estimate.

### 2. Backend readiness

- [ ] FastAPI production entrypoint and startup/shutdown lifecycle reviewed.
- [ ] Health and readiness endpoints tested without exposing configuration or secrets.
- [ ] API authentication and authorization tested for both allowed and denied access.
- [ ] CORS allowlist, cookie settings, CSRF protections, trusted hosts and WebSocket origin/authentication controls tested from a real browser.
- [ ] Request size limits, timeouts, concurrency limits, rate limits and error handling reviewed.
- [ ] AI provider keys and other sensitive credentials stored only in backend-side secret management.
- [ ] AI usage limits, timeout/retry policy, failure handling and data-retention implications reviewed.
- [ ] Logs and traces checked for accidental exposure of passwords, tokens, API keys or private user content.

### 3. Database readiness

- [ ] Production database design, relationships, constraints, indexes and connection-pool limits reviewed.
- [ ] Separate development, staging and production databases configured.
- [ ] Application database role uses least privilege and is not a superuser.
- [ ] Database is not publicly reachable; TLS and network restrictions are verified.
- [ ] Every production schema change has a reviewed, repeatable migration.
- [ ] Migration ordering, compatibility with the previous application version and failure recovery are demonstrated.
- [ ] Automated backups and retention are configured.
- [ ] A restore has actually been tested and the evidence recorded; a statement that backups are enabled is not enough.

### 4. Hosting, networking and secrets

- [ ] Frontend and backend deployment targets are documented separately.
- [ ] API hostname, DNS records, TLS certificate ownership and renewal process documented.
- [ ] Backend-to-database connectivity is private or network-restricted.
- [ ] Development, staging and production secrets are separate.
- [ ] No production secrets appear in Git, browser code, frontend build artifacts, screenshots, logs or documentation.
- [ ] Access is granted to named people using least privilege; no shared personal account passwords or MFA recovery codes.
- [ ] Temporary deployment access has an owner, expiry/revocation plan and audit trail.

### 5. Staging acceptance

- [ ] Frontend works while the production backend is not configured.
- [ ] Staging frontend connects only to the staging API.
- [ ] API, authentication, authorization, WebSocket and AI integration tests pass.
- [ ] Database migrations, reads/writes, backup and restore tests pass.
- [ ] Browser security checks pass for CORS, cookies, CSRF and WebSocket origin controls.
- [ ] Monitoring, alerting, log redaction and service health checks are demonstrated.
- [ ] A failed deployment and rollback to the last known-good release are rehearsed.

### 6. Production operations

- [ ] Release sequence and responsible operator documented.
- [ ] Production migration and rollback plan reviewed before execution.
- [ ] Deployment health checks and post-release smoke tests defined.
- [ ] Monitoring dashboards, alert destinations and incident contacts confirmed.
- [ ] Secret rotation, backup restoration and incident response runbooks handed over.
- [ ] Known risks, limitations, costs and unresolved work explicitly recorded.

## Mandatory knowledge-transfer session

Before production approval, the engineer must walk the ASTRA owner through the real staging deployment and explain:

1. How the frontend, backend, database and AI services communicate.
2. Where each service runs and why that hosting model was selected.
3. How environment configuration and secrets are supplied without exposing them.
4. How DNS, HTTPS, CORS, cookies and WebSocket connections fit together.
5. How database migrations, backups and restores work.
6. How logs, metrics, alerts and health checks are used to diagnose an incident.
7. How to roll back an application release and recover from a failed migration.

The owner should be able to describe the deployment path and identify the location of the relevant runbooks before signing the release approval. The purpose is real understanding, not a ceremonial meeting.

## Release record and sign-off

Complete this section for every production release. Do not write secret values here.

- Release identifier / Git commit:
- Frontend version:
- Backend version:
- Database migration revision:
- Staging deployment URL:
- Staging test evidence:
- Backup/restore evidence:
- Rollback rehearsal evidence:
- Architecture and cost review document:
- Outstanding risks and accepted mitigations:

### Engineering sign-off

- Engineer's name and professional role:
- Review date:
- Systems and changes reviewed:
- Tests and operational evidence examined:
- Findings requiring follow-up:
- Residual risks:
- Engineering recommendation: **GO / NO-GO**
- Engineer's sign-off:

### ASTRA owner approval

- Owner's review date:
- Knowledge-transfer session completed:
- Release evidence reviewed:
- Production cost and access changes understood:
- Final decision: **APPROVE / REJECT**
- Owner's sign-off:

A production deployment is not approved while required evidence or either sign-off is missing.

## Access rules

- Keep the ASTRA owner's Vercel account, MFA and recovery methods private.
- Do not give out personal GitHub, Vercel, cloud-hosting or database passwords. Give collaborators their own named accounts and the minimum role needed.
- Never store production access tokens in the repository or frontend.
- Prefer short-lived, project-scoped deployment credentials where the provider supports them, and revoke temporary access after the release.
- Do not attach the official domain to an unreviewed project or an unverified deployment.

## Current status

This is the release policy and evidence template; it is not proof that a backend, production database, external host, backup system or staging environment has already been deployed. Those systems must be provisioned, tested and recorded before the production approval section can be completed.
