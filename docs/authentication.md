# ASTRA account authentication

## Current implementation

The feature branch contains a backend-first, cookie-based account flow:

- Registration creates a pending account and queues a one-time email verification message after the database transaction commits.
- Passwords are hashed with Argon2id through `pwdlib`; plaintext passwords are never stored.
- Verification and password-reset tokens are random, time-limited, one-use values. Only SHA-256 token hashes are stored.
- Login creates a server-side session. The browser receives an HttpOnly session cookie; logout revokes that session.
- `GET /auth/me` returns the current verified account.
- Password reset invalidates all active sessions for that account.
- Browser mutations use a double-submit CSRF token and an explicit Origin allowlist.
- The verification link opens a confirmation page; the token is consumed only after the user presses Verify, so an email security scanner's GET request does not activate the account.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/auth/csrf` | Issue CSRF cookie and token |
| POST | `/auth/register` | Create account and send verification |
| GET | `/auth/verify-email?token=...` | Render confirmation form |
| POST | `/auth/verify-email` | Consume verification token |
| POST | `/auth/login` | Create session |
| POST | `/auth/logout` | Revoke session |
| GET | `/auth/me` | Current account |
| POST | `/auth/password-reset/request` | Request reset (generic response) |
| GET | `/auth/password-reset?token=...` | Render password reset form |
| POST | `/auth/password-reset/confirm` | Set new password and revoke sessions |

## Required environment

- `DATABASE_URL`: managed PostgreSQL connection string.
- `ASTRA_API_PUBLIC_URL`: public base URL of the FastAPI API, without a trailing slash; verification/reset links are sent to this host.
- `ASTRA_ENVIRONMENT`: set to `production` so localhost origins are not added to the allowlist.
- `ASTRA_ALLOWED_ORIGINS`: comma-separated exact browser origins, e.g. `https://astra-cosmic-discovery.vercel.app`.
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`: SMTP delivery settings.
- `SMTP_USE_SSL`: set to `true` for implicit TLS providers; otherwise STARTTLS is used.
- `SESSION_COOKIE_SECURE`: keep `true` in production.
- `SESSION_COOKIE_SAMESITE`: use `none` only when frontend and API are cross-site; this requires Secure cookies. Prefer same-site deployment/proxying where possible.
- `SESSION_COOKIE_DOMAIN`: normally leave unset to keep the cookie host-only.

The frontend currently has no account screens/API integration. These endpoints are backend foundations; public discovery and chat remain usable without an account.

## Production gates

Do not advertise this as production-ready or GDPR-compliant yet. Before accepting public accounts, configure and test the real SMTP provider, database backups/restore, TLS, allowed origins, cookie behavior on the actual frontend/API domains, and shared rate limiting at the API gateway or with a distributed store. Add monitoring and abuse controls, review data-retention periods and privacy notices, and obtain jurisdiction-specific legal review. The current rate limiting is not implemented in the application, so production traffic must be protected by a shared gateway/WAF limit before account endpoints are exposed.
