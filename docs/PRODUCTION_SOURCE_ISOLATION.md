# ASTRA production source isolation

## Why this is needed

The ASTRA development repository is used for day-to-day product work and collaboration. A person with GitHub repository Admin access can push code and change repository settings. That access is separate from Vercel account access, but a connected Vercel Git integration can turn Git pushes into deployments automatically.

The current ASTRA Vercel project was observed linked to this development repository. Therefore, keeping Vercel administrator access private is not enough while that Git connection remains active: Git pushes can still trigger deployment events through the integration.

## Immediate owner action: disconnect the current Git integration

The ASTRA owner should do this from the Vercel account:

1. Open the Vercel dashboard and select `astra-cosmic-discovery`.
2. Open **Settings → Git**.
3. Under **Connected Git Repository**, select **Disconnect**.
4. Verify the current public deployment and attached domain still serve the last known-good version.
5. Record the date and confirm that a test push to the development repository no longer creates a Vercel deployment.

This is an account-level action. Repository code cannot disconnect a Vercel integration. Disconnecting the Git repository does not delete the GitHub repository; future releases must use an explicitly authorized deployment path.

The root `vercel.json` also sets `git.deploymentEnabled: false`. Keep this guard even if a Git connection is later restored, but do not assume it is active on the live Vercel project until a deployment/configuration sync has applied it.

## Stronger long-term model: separate development and production source

When ready, use two repositories:

### Development repository

- Contains ongoing ASTRA frontend/backend development, tests, migrations and engineering documentation.
- Can remain available to the existing collaborators.
- Repository Admin access here must not imply production deployment access.

### Production release repository

- A separate private repository owned and administered by the ASTRA owner.
- Contains only reviewed, release-ready commits or a verified release snapshot.
- Does not grant access to collaborators who only need development-repository access.
- Receives changes only through a deliberate, reviewed promotion process.
- Vercel's official frontend project is connected to this repository only, not the general development repository.

An experienced engineer reviews the development changes, verifies the release artifact and helps prepare the promotion. The ASTRA owner approves the exact commit that enters the release repository. No automatic mirror or push-through from the development repository is permitted.

This separation means that a person with access to the development repository cannot trigger an official Vercel deployment just by pushing to it. It does not stop someone from creating an unrelated copy of the public code under their own hosting account; that copy cannot control ASTRA's official Vercel project or domain without the corresponding account permissions.

## Backend and database separation

The backend host, database provider, DNS provider and secret manager must have their own named accounts and least-privilege roles. The Vercel frontend project must not receive database credentials, AI provider keys, session-signing keys or backend-only secrets.

Production backend deployment and database migrations remain a separate release process requiring the engineering evidence in `docs/PRODUCTION_ENGINEERING_REVIEW.md`.

## Credential rule

Do not share the ASTRA owner's personal GitHub, Vercel or cloud account password, MFA codes or recovery methods. The father already has his own GitHub repository Admin access; he should continue using his own account. Where more access is needed, invite a named account with the minimum required role.

If the owner gives another person the owner's personal account credentials or unrestricted administrator access, repository separation cannot protect production from that person. No code-level guard can override the account owner.

## Current status

- Development repository: existing ASTRA repository.
- Current Vercel Git connection: observed connected to the development repository.
- Repository config: Git-triggered Vercel deployment disabled in the release branch; not yet merged/applied to the live project.
- Immediate Vercel Git disconnection: **not yet performed**.
- Separate private production release repository: **proposed, not created**.
- Backend production hosting and production database: **not deployed by this change**.

No production domain, DNS record, Vercel project setting or deployment was changed by this document.
