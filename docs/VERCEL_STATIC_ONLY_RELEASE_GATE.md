# ASTRA Vercel static-only release gate

## Purpose

Vercel is approved for ASTRA's browser frontend only. The official FastAPI backend is packaged as a Docker image and operated as a container on an independently managed container host. PostgreSQL is a separately managed persistent service. AI orchestration, WebSockets, workers, database access and production secrets remain outside the Vercel frontend project.

The root `vercel.json` is intended to build only the approved static frontend and disable automatic Git-triggered deployments. This is a configuration guardrail, not an unbreakable security boundary: an authorized Vercel administrator can change project settings, deploy manually or create another project.

## Required release verification

- Confirm the actual Vercel build output contains only approved frontend assets and zero backend/serverless functions.
- Build the backend from the reviewed `Dockerfile`; deploy the immutable image to the approved container host.
- Keep PostgreSQL separately managed, network-restricted, encrypted in transit and backed up.
- Inject AI and database credentials through the backend host's secret manager; never bake them into an image or frontend bundle.
- Validate API, authentication, WebSocket, migrations, staging, backup/restore, monitoring and rollback before production approval.
- Require engineering review and explicit ASTRA owner approval for production releases.

See [Containerized Backend Operations](./CONTAINERIZED_BACKEND_OPERATIONS.md) for Docker, Compose and the production release checklist, and [Production Engineering Review](./PRODUCTION_ENGINEERING_REVIEW.md) for the sign-off requirements.

## Security limitation

Docker establishes the supported production packaging and runtime contract. It does not make the source code impossible to deploy elsewhere. Anyone with unrestricted repository and hosting-account access can alter the code or deploy a separate copy. Enforce production ownership through separate named accounts, least-privilege IAM, protected environments and independent release approval—not intentional breakage or hidden sabotage.
