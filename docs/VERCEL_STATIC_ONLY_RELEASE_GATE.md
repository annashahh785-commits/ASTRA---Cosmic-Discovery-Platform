# ASTRA Vercel static-only release gate

## Purpose

Vercel is approved for ASTRA's browser frontend only. FastAPI, WebSockets, workers, database access, migrations, AI orchestration and production secrets must run outside Vercel.

## Enforced repository boundary

The root `vercel.json` explicitly sends only files under
`frontend-claude/ASTRA_NASA_frontend/` to the `@vercel/static` builder.
The GitHub Actions workflow `.github/workflows/vercel-static-boundary.yml`
rejects changes that remove the explicit build list, add a non-static builder,
or point a Vercel build outside the approved frontend directory.

This is a technical guardrail, not an unbreakable security boundary. A repository
administrator can change or remove the configuration and workflow. Protect the
production branch with required reviews and restrict Vercel project/team access
to trusted maintainers.

## Required Vercel project settings

- Root Directory: repository root (so the root static-only `vercel.json` is applied).
- Do not override the configuration with dashboard build settings.
- Do not add Vercel Functions, API routes, Python runtime, cron jobs or backend
  handlers to this project.
- Confirm the deployment build output contains only frontend assets and zero
  Functions/Lambdas. A green deployment status is not sufficient evidence.
- Keep the custom domain on the verified frontend deployment only.

If Vercel cannot honor the static-only configuration in the selected project
settings, stop the release. Do not work around the restriction by adding backend
routes to this project.

## Separate backend release process

The backend release requires a separately approved hosting target and:
- a written architecture and cost proposal;
- a staging environment and successful API, authentication and WebSocket tests;
- managed PostgreSQL with restricted network access, migrations, backups and a
  demonstrated restore procedure;
- secrets stored only in the backend host's secret manager;
- reviewed CORS, CSRF, cookie, WebSocket-origin and authorization controls;
- monitoring, alerting, rollback and incident runbooks.

The frontend's `window.ASTRA_API_BASE` must remain unset until the separately
hosted backend passes staging verification and the owner approves the connection.

## Human approval and learning gate

Before any production backend deployment or domain cutover, the ASTRA owner must
participate in a review with an experienced software/infrastructure engineer.
The engineer must explain the architecture, hosting choices, database/network
boundaries, secret handling, release procedure, rollback and operational costs.
The owner must approve the written plan before production credentials or DNS
changes are granted.

This consultation is an operational approval requirement, not something Vercel
can independently enforce. Enforce it with repository branch protection,
deployment-environment reviewers and restricted hosting-account permissions.
Never share passwords or production secrets in chat or commit them to Git.

## Verification after applying this branch

1. Open a test Vercel project and set its Root Directory to the repository root.
2. Deploy this branch without attaching the production domain.
3. Inspect the deployment output and confirm zero Serverless Functions/Lambdas.
4. Confirm the frontend loads and backend-dependent features report that the
   backend is not configured.
5. Deploy the backend only after the engineer-led review and staging acceptance
   criteria above.
6. If the Vercel builder rejects the static glob or produces unexpected output,
   stop and revise the configuration based on the actual build logs; do not
   declare the boundary verified until deployment inspection passes.
