# ASTRA Vercel static-only release gate

## Purpose

Vercel is approved for ASTRA's browser frontend only. FastAPI, WebSockets, workers, database access, migrations, AI orchestration and production secrets must run outside Vercel.

The official Vercel project must not publish a new version just because somebody pushes to GitHub. The root `vercel.json` sets:

```json
{
  "git": {
    "deploymentEnabled": false
  }
}
```

This disables automatic Git-triggered deployments for the Vercel project. It does not disable deliberate deployments by someone who has authorized access to the Vercel project. The currently hosted website remains on its existing deployment until an authorized release is performed; this repository change alone does not change the live project.

## Enforced repository boundary

The root `vercel.json` has exactly one build target. The backend entrypoint and SQLAlchemy engine also reject Vercel runtime markers, so attempting to run the FastAPI backend in Vercel fails explicitly rather than falling back to a serverless database pool. The Render Blueprint is configured with `autoDeployTrigger: "off"` and declares no database resource.

- source: `frontend-claude/ASTRA_NASA_frontend/**/*`
- builder: `@vercel/static`

The GitHub Actions workflow `.github/workflows/vercel-static-boundary.yml` validates that:
- automatic Git deployments remain disabled;
- the only configured builder is the approved static builder;
- the only build input is the approved frontend directory;
- no Vercel Functions or cron jobs are configured in this project;
- the Render backend Blueprint has automatic deploys explicitly disabled and does not provision a database;
- the approved frontend directory and its `index.html` exist.

The FastAPI runtime guard is in `app/core/deployment.py`, is invoked by `app/main.py` and `app/database/session.py`, and is covered by `tests/test_deployment_policy.py` and a database-engine test. This is an intentional platform restriction for the backend, not a claim that the code is impossible to change.

This repository check is a guardrail, not an unbreakable security boundary. A repository administrator can change or remove code and workflows. A Vercel project/team administrator can change hosting settings or create a separate project. The actual production control is to keep Vercel and infrastructure credentials separate from GitHub access and limit them to named people.

## Required Vercel project settings

- Root Directory: repository root, so the root `vercel.json` is applied.
- Do not override the static-only configuration with dashboard build settings.
- Keep automatic Git deployments disabled.
- Do not add Vercel Functions, API routes, Python runtime, cron jobs or backend handlers to this project.
- Confirm the resulting deployment contains only frontend assets and zero Functions/Lambdas. A green deployment status is not sufficient evidence.
- Keep the official custom domain on the reviewed frontend deployment only.

If Vercel cannot honor the static-only configuration in the selected project settings, stop the release. Do not work around the restriction by adding backend routes to this project.

## Production source isolation

See `docs/PRODUCTION_SOURCE_ISOLATION.md` for the immediate Vercel Git-disconnection step and the stronger long-term model that separates the collaborative development repository from an owner-controlled production release repository. The current Vercel project is still linked to the development repository until the owner disconnects it in Vercel Settings → Git; this PR does not perform that account-level action.

## Official frontend release procedure

A Git push or merge is not a release. A production frontend release requires all of the following:

1. The change is reviewed and the required CI checks pass.
2. The intended Git commit is identified and reviewed.
3. An experienced engineer reviews the Vercel build boundary and release/rollback plan.
4. The branch is built and tested in a non-production deployment or equivalent controlled preview.
5. The output is inspected to confirm that it contains only static frontend assets and zero Functions/Lambdas.
6. The ASTRA owner reviews the evidence and authorizes the production release.
7. An authorized operator manually deploys the reviewed commit through the owner-controlled Vercel project.
8. Post-release smoke checks pass and the previous known-good deployment remains available for rollback.

Keep Vercel account access, MFA and recovery methods private. Do not give out a personal Vercel login. A named engineer may receive only the minimum temporary deployment access required for an approved release, where the plan/provider supports it. Revoke temporary access after the work is complete.

## Separate backend release process

The backend release requires a separately approved hosting target and:
- a written architecture and cost proposal;
- a staging environment and successful API, authentication and WebSocket tests;
- managed PostgreSQL with restricted network access, reviewed migrations, backups and a demonstrated restore procedure;
- secrets stored only in the backend host's secret manager;
- reviewed CORS, CSRF, cookie, WebSocket-origin and authorization controls;
- monitoring, alerting, rollback and incident runbooks;
- a completed engineering review and owner approval recorded in `docs/PRODUCTION_ENGINEERING_REVIEW.md`.

The frontend's `window.ASTRA_API_BASE` must remain unset until the separately hosted backend passes staging verification and the owner approves the connection.

## Human approval and learning gate

Before any production backend deployment, database migration or domain cutover, the ASTRA owner must participate in a review with an experienced software/infrastructure engineer.

The engineer must explain the architecture, hosting choices, network and database boundaries, secret handling, release procedure, backups, rollback, monitoring and operational costs. The owner must be able to describe the production flow and approve the written plan before production credentials or DNS changes are granted.

This is an operational approval requirement, not something repository code or Vercel can independently guarantee. Enforce it through named accounts, appropriate hosting permissions, branch protection/review settings and a completed release record. A repository administrator can alter repository guardrails; do not describe them as impossible to bypass.

Never share passwords, MFA recovery codes, production tokens or database credentials in chat or commit them to Git.

## Verification required before declaring this boundary complete

1. Deploy this branch to a temporary Vercel project with the repository root as Root Directory; do not attach the production domain.
2. Confirm the Vercel configuration accepts the static build glob and serves the frontend correctly.
3. Inspect the deployment output and confirm zero Serverless Functions/Lambdas and no Python runtime.
4. Confirm backend-dependent frontend features show a clear not-configured/offline state and do not call same-origin backend routes.
5. Confirm a Git push does not automatically create a deployment for the official project after the setting is active.
6. Demonstrate that an authorized manual deployment can publish the reviewed frontend commit and that rollback to the previous deployment works.
7. Keep the backend and production database undeployed until the separate engineering review, staging acceptance and owner approval are complete.

No actual Vercel deployment has been inspected as part of this repository change. If the builder rejects the static glob or produces unexpected output, stop and revise the configuration based on real build logs; do not call the boundary verified until the deployment artifact is inspected.
