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

The browser account page exposes registration, email verification, sign-in, password reset, account profile, saved items, investigation history, privacy export, and account deletion. The main ASTRA site and Cosmic Rush entry points are protected at the FastAPI route layer and require a verified signed-in session; unauthenticated visitors receive a server-side redirect to the account page and are returned to the page they requested after sign-in. A client-side session check remains as defence in depth. Account service errors fail closed with an unavailable message rather than exposing the protected site. The browser prefers the authenticated WebSocket path and falls back to authenticated HTTP only when the WebSocket handshake itself cannot be established. The WebSocket persists authenticated turns and returns a conversation ID for follow-up messages. Request IDs correlate replies, payload and per-connection limits are enforced, investigations have a bounded timeout, and active sessions are revalidated before turns and before persistence. Cookie-bearing WebSocket handshakes require an exact allowed Origin. Anonymous HTTP chat remains available to API clients; the website itself is account-gated.

## Production gates

Do not advertise this as production-ready or GDPR-compliant yet. Before accepting public accounts, configure and test the real SMTP provider, database backups/restore, TLS, allowed origins, cookie behavior on the actual frontend/API domains, and shared rate limiting at the API gateway or with a distributed store. Add monitoring and abuse controls, review data-retention periods and privacy notices, and obtain jurisdiction-specific legal review. The current rate limiting is not implemented in the application, so production traffic must be protected by a shared gateway/WAF limit before account endpoints are exposed.


## Account-owned data endpoints

All endpoints below require a verified signed-in account. Every query is scoped to the session owner; resource IDs supplied by a client never grant access by themselves. Mutating requests also require the CSRF cookie/header pair and an allowed Origin.

| Method | Path | Purpose |
|---|---|---|
| GET | `/account/discoveries` | List saved NASA/ESA discoveries |
| POST | `/account/discoveries` | Save a discovery (idempotent for duplicate source URLs) |
| DELETE | `/account/discoveries/{id}` | Remove an owned discovery |
| GET | `/account/events` | List saved astronomy events |
| POST | `/account/events` | Save an Astrovents event |
| DELETE | `/account/events/{id}` | Remove an owned event |
| GET | `/account/preferences` | Read validated preferences |
| PUT | `/account/preferences` | Replace supported preference settings |
| GET | `/account/conversations` | List owned conversations |
| POST | `/account/conversations` | Create a conversation |
| GET | `/account/conversations/{id}` | Read an owned conversation and messages |
| POST | `/account/conversations/{id}/messages` | Append a bounded user/assistant message |
| DELETE | `/account/conversations/{id}` | Delete an owned conversation and its messages |
| GET | `/account/notifications` | List owned notifications, optionally unread only |
| POST | `/account/notifications/{id}/read` | Mark one owned notification as read |
| POST | `/account/notifications/read-all` | Mark all owned notifications as read |
| GET | `/account/privacy/export` | Download a JSON export of account data |
| POST | `/account/delete` | Permanently delete account data after password re-authentication |

Discovery URLs are restricted to HTTPS NASA/ESA domains, snapshots and messages have size limits, and preference keys/types are allowlisted. The export intentionally excludes password hashes, session tokens, and internal security records. Account deletion requires the exact confirmation phrase `DELETE MY ACCOUNT` plus the current password; it removes owned records and clears browser cookies.

The HTTP `/chat` handler saves authenticated turns, including source and evidence metadata, and returns the conversation ID. The browser prefers the authenticated WebSocket path; it falls back to HTTP only when the WebSocket handshake cannot be established, avoiding retries after a message may already have been processed. WebSocket messages carry request IDs, enforce payload and per-connection limits, have a bounded investigation timeout, and revalidate authenticated sessions before each turn and again before persistence. Cookie-bearing handshakes enforce the exact allowed frontend Origin. Anonymous HTTP chat remains available to API clients, but the website itself is account-gated.

## In-app notifications

ASTRA stores notifications in `user_notifications`. Account verification, successful sign-in, password changes, saved discoveries, and saved sky events create notifications in the same database transaction as the action that triggered them. Signed-in users can list their own notifications, filter unread items, mark one notification read, or mark all notifications read. The account page displays the notification centre and refreshes it while the page is visible. Notification delivery is currently in-app only; email, browser push, and a background delivery worker are not configured.
