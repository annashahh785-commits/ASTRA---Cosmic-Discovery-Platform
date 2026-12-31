# ASTRA account features — release configuration

The account API is same-origin with the Vercel-hosted FastAPI application. Keep the existing public site URL as the production origin:

`https://astra-cosmic-discovery.vercel.app`

## Required Vercel environment variables

Configure these for **Production** before promoting the account release:

| Variable | Purpose | Secret? |
|---|---|---|
| `DATABASE_URL` | Managed PostgreSQL connection URL using SQLAlchemy's psycopg driver | Yes |
| `ASTRA_ENVIRONMENT` | Set to `production` to enable production security behaviour | No |
| `ASTRA_ALLOWED_ORIGINS` | Exact browser origin: `https://astra-cosmic-discovery.vercel.app` | No |
| `ASTRA_API_PUBLIC_URL` | Public base URL used in verification and reset emails; same canonical URL | No |
| `SMTP_HOST` | Outbound mail provider host | No |
| `SMTP_PORT` | Usually `587` for STARTTLS or `465` for implicit TLS | No |
| `SMTP_FROM_EMAIL` | Verified sender address | No |
| `SMTP_USERNAME` | Mail provider username, if required | Yes |
| `SMTP_PASSWORD` | Mail provider credential, if required | Yes |
| `SMTP_USE_SSL` | Set `true` for implicit TLS on port 465; otherwise STARTTLS is used | No |
| `SESSION_COOKIE_SECURE` | Set to `true` | No |
| `SESSION_COOKIE_SAMESITE` | Set to `lax` for the same-origin app | No |

Keep model-provider credentials already used by ASTRA in the appropriate Vercel secret environment variables. Never place credentials in source control or browser-visible variables.

## Database release procedure

1. Provision a managed PostgreSQL database and store its connection URL as the encrypted `DATABASE_URL` environment variable.
2. Take a backup before the first production schema change.
3. Run `alembic upgrade head` once against that database as a controlled release step.
4. Verify `alembic current` reports the expected revision.
5. Deploy the tested application build only after migrations succeed.

Do not use SQLite or a local filesystem database for production account records. Do not run migrations at every serverless function startup.

## Preview environment

Use a separate preview database and mail credentials. Set `ASTRA_ALLOWED_ORIGINS` to the exact Vercel branch-preview origin being tested, and set `ASTRA_API_PUBLIC_URL` to that preview URL. Do not point previews at production account data.

## Go-live checks

- Registration sends a real verification email and the link activates the account.
- Login creates a secure, HTTP-only session cookie.
- Password-reset email is delivered; its one-time link changes the password and revokes existing sessions.
- Saved discoveries, saved events, preferences and investigation history persist in PostgreSQL and remain owner-scoped.
- Data export downloads without credentials or session tokens.
- Account deletion re-authenticates and removes associated personal records.
- Verify the public production health endpoint and account journey after deployment.
