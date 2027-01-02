# ASTRA PostgreSQL platform data architecture

## Purpose and ownership
PostgreSQL is ASTRA's durable source of truth for account identity and user-owned
records, normalized Discovery catalogue metadata, user-content relationships,
astronomy event/observation snapshots, ingestion status, notifications and
background-job state. Migration 0001 creates account data; migration 0002 adds
platform-wide data; migration 0003 adds the versioned scientific knowledge registry and retrieval chunks.

- `users`, sessions and auth tokens own identity and authentication state.
- `content_sources` and `content_items` store normalized, source-attributed
  Discovery metadata; media binaries remain in object storage.
- `content_interactions` stores likes, bookmarks and view events.
- `user_interests` stores explicit personalization preferences.
- `astronomy_events` stores source-attributed event records.
- `astronomy_observations` stores timestamped observations, not a claim that
  an old cached value is live.
- `data_sync_runs` records ingestion outcomes without credentials.
- `user_notifications` stores durable in-app notification state.
- `background_jobs` is a persistence primitive only; a worker/queue consumer
  and retry policy still need to be implemented before using it for jobs.

## Implemented application integration
- Discovery feed fetches a bounded NASA/ESA batch, persists normalized records
  and sync-run status, and can serve persisted records when both providers fail.
- The astronomy calendar endpoint persists provider-attributed event snapshots
  and sync-run status.
- Authenticated users can create/read/delete content interactions and replace
  their normalized interest list. All such queries are scoped to the session's
  authenticated user ID.
- Authenticated chat turns and conversation titles are protected with
  application-layer encryption when a production key is configured.
- Existing account routes persist saved discoveries/events, preferences,
  conversations and messages, and provide account export/deletion workflows.

The current repository branch does not contain an Observatory observation API
implementation, so `astronomy_observations` is schema capability only. It
must be connected to the Observatory service when that module is integrated.
Notifications and background jobs also have schema capability but no delivery
worker/API yet. AI retrieval currently reads bundled public science documents
and uses local BM25; those source documents are not user-private records and
are not yet indexed into PostgreSQL.

## Data protection and security
1. Use separate least-privilege runtime and migration roles. The runtime role
   must not own the schema or have DDL privileges.
2. Require TLS for remote PostgreSQL. Production defaults to `sslmode=require`;
   prefer `ASTRA_DB_SSLMODE=verify-full` with a trusted CA configured when the
   PostgreSQL host supports certificate verification.
3. Set `ASTRA_DATA_ENCRYPTION_KEY` to a separately generated Fernet key in the
   production secret manager. Generate it locally with:
   `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
   Never commit it, log it, send it in chat, or put it in frontend variables.
   Production chat writes fail closed if this key is missing.
4. Application-layer encryption currently covers conversation titles, message
   bodies, source metadata and evidence metadata. It does not encrypt every
   database column. Passwords are one-way Argon2 hashes; session and one-time
   token values are stored as hashes. Email/profile fields require database
   disk encryption and access controls.
5. Enable encrypted disks/volumes and encrypted backups on the PostgreSQL host.
   TLS protects transport; application encryption protects selected fields;
   neither replaces host hardening, least privilege or backup controls.
6. Keep credentials in server-side secret configuration only. Never expose
   `DATABASE_URL`, SMTP credentials or encryption keys to browser code.
7. Take a backup before migrations, run Alembic as a controlled release step,
   and verify the resulting revision. Never run schema migrations on each
   application startup or serverless invocation.
8. Bound connection pools. Vercel/serverless execution uses `NullPool` to avoid
   retaining oversized per-instance pools; a managed PgBouncer-compatible
   endpoint may still be appropriate depending on server limits.
9. Back up on a defined schedule and test restoration. A backup never restored
   is not a verified recovery plan.
10. Monitor availability, connection counts, disk, query latency, locks,
    backup status and migration revision. Redact credentials and personal data.
11. Apply retention, minimization, consent, export and deletion rules. Do not
    persist anonymous requests or sensitive location data without a defined
    purpose and user-facing policy.

## Important encryption migration note
The application encryption format is version-prefixed. Existing plaintext rows
remain readable for backward compatibility. If any real conversations were
stored before the encryption key was enabled, run a controlled backfill while
the key is available before treating those rows as encrypted. Do not rotate or
replace the key without a tested re-encryption/rotation procedure and a secure
backup of the key. This branch has not been connected to a production database.

## Remaining implementation before production readiness
- Add and test an Observatory API/service that persists observations with
  timestamps, provider provenance and location minimization.
- Implement notification APIs and a reliable background worker/queue consumer;
  do not treat the job table alone as a working queue.
- Add API tests for event persistence, database outage paths and migrations
  against a real isolated PostgreSQL instance.
- Review and harden rate limits, session lifecycle, audit coverage and privacy
  retention policies across all routes.
- Verify backup/restore, encryption-key recovery and least-privilege database
  roles on the actual server.

## Release verification
- Run Alembic upgrade against isolated PostgreSQL and inspect constraints,
  indexes and revision history.
- Run the full backend suite and integration tests, not only SQLite metadata
  tests.
- Verify user A cannot read or mutate user B's records.
- Verify duplicate upstream items and duplicate likes/bookmarks are idempotent;
  repeated view events remain recordable.
- Verify provider failures do not overwrite good data with empty results.
- Exercise database outage handling, backup restoration and key recovery.
