# ASTRA PostgreSQL platform data architecture

## Scope
PostgreSQL is the durable source of truth for account identity and account-owned
records, normalized Discovery catalogue metadata, user-content relationships,
astronomy event/observation snapshots, ingestion status, notifications and
background-job state. Existing account tables remain defined by migration
0001; migration 0002 adds platform-wide modules.

## Data ownership
- `users` owns private user data. Every user-owned query must scope by the
  authenticated user ID; never accept an owner ID from an untrusted client.
- `content_sources` identifies upstream publishers/providers.
- `content_items` stores normalized metadata and provenance, not media bytes.
- `content_interactions` and `user_interests` store personalization signals.
- `astronomy_events` stores source-attributed event records.
- `astronomy_observations` stores timestamped provider observations. These
  are historical snapshots, not a claim that a cached value is live.
- `data_sync_runs` records ingestion outcomes without storing secrets.
- `user_notifications` stores durable in-app notification state.
- `background_jobs` is a persistence primitive, not a complete worker system.

## Operational requirements
1. Use a dedicated PostgreSQL database and separate least-privilege runtime and
   migration roles. Runtime must not have schema-owner privileges.
2. Require TLS for remote connections. Keep credentials in server-side secret
   configuration only; never commit connection strings.
3. Use Alembic for schema evolution. Take a backup before production migration,
   run migrations as a controlled release step, and verify the revision.
4. Use bounded connection pools. For serverless deployments, size pool capacity
   against the database's connection limit and deployment concurrency; consider
   a PostgreSQL-compatible pooler where appropriate.
5. Back up on a defined schedule and test restoration. A backup that has never
   been restored is not a verified recovery plan.
6. Monitor availability, connections, disk, query latency, locks, replication/
   backup status and migration revision. Redact credentials and personal data.
7. Keep image/video binaries in object storage. Store their metadata and
   controlled references in PostgreSQL.
8. Do not persist every anonymous request by default. Apply consent, retention,
   minimization and deletion/export rules to user data.
9. Use transactions and unique constraints to make writes safe under retries.
10. Do not run migrations during application startup or in every serverless
    invocation.

## Integration boundary
Migration 0002 and its ORM models establish schema capability. Existing account
routes already persist account-owned saved discoveries/events, preferences and
chat history. Discovery feed ingestion, interaction APIs, Observatory snapshot
persistence, notifications and background-job execution still require explicit
service/route integration and tests before those features can be described as
database-backed.

## Release verification
- Run Alembic upgrade against an isolated PostgreSQL test database.
- Verify metadata and constraints; run downgrade/upgrade tests where safe.
- Run backend tests and add integration tests for each service.
- Verify user A cannot read or mutate user B's records.
- Verify duplicate upstream items and duplicate interactions are idempotent.
- Verify provider failures do not overwrite good data with empty results.
- Exercise backup restoration and database outage handling.
