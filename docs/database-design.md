# ASTRA — Database Design and Data Dictionary

**Status:** Logical design implemented as SQLAlchemy ORM models and initial Alembic migration on the feature branch; managed database provisioning and live migration are pending  
**Database:** Managed PostgreSQL  
**ORM/migrations target:** SQLAlchemy 2.x and Alembic  
**Primary key convention:** UUID  
**Timestamp convention:** UTC, timezone-aware  
**Scope:** First account-enabled release

## 1. Implementation status

The account schema is represented in `app/models/account.py`; the declarative base and session lifecycle live in `app/database/`; Alembic is configured in `alembic.ini` and `migrations/`; the first PostgreSQL migration is `migrations/versions/0001_account_schema.py`. The schema metadata is covered by isolated SQLite tests. No live managed database has been created, and the migration has not been applied to a hosted database.

## 2. Storage boundaries

PostgreSQL is the source of truth for account-owned application data: identity, sessions, profiles, saved items, preferences, conversations, messages, privacy requests, and applicable consent/security records.

The current scientific investigation path uses local BM25 retrieval over curated astronomy documents. Chroma/embedding code is present in the repository but is not invoked by the active investigation-chain path audited for this design. Do not move scientific chunks or embeddings into the account schema. Any future vector-store activation is a separate architecture decision.

Public NASA/ESA discovery and Astrovents data remain upstream data. A saved item stores a canonical source reference and a bounded snapshot, not an uncontrolled mirror of the upstream catalogue.

## 3. Entity relationship diagram

The diagram is logical. Exact column types, indexes, constraints, and migration details are specified below.

~~~mermaid
erDiagram
    USERS ||--|| USER_PROFILES : has
    USERS ||--o{ USER_SESSIONS : owns
    USERS ||--o{ AUTH_TOKENS : receives
    USERS ||--o{ SAVED_DISCOVERIES : saves
    USERS ||--o{ SAVED_EVENTS : saves
    USERS ||--o{ CONVERSATIONS : owns
    CONVERSATIONS ||--o{ MESSAGES : contains
    USERS ||--|| USER_PREFERENCES : configures
    USERS ||--o{ PRIVACY_REQUESTS : submits
    USERS ||--o{ CONSENT_RECORDS : records
    USERS o|--o{ SECURITY_AUDIT_EVENTS : subject

    USERS {
        uuid id PK
        varchar email
        varchar password_hash
        varchar account_status
        timestamptz email_verified_at
        timestamptz created_at
        timestamptz updated_at
    }
    USER_PROFILES {
        uuid id PK
        uuid user_id FK
        varchar display_name
        timestamptz created_at
        timestamptz updated_at
    }
    USER_SESSIONS {
        uuid id PK
        uuid user_id FK
        varchar token_hash UK
        timestamptz expires_at
        timestamptz revoked_at
        timestamptz created_at
    }
    AUTH_TOKENS {
        uuid id PK
        uuid user_id FK
        varchar purpose
        varchar token_hash UK
        timestamptz expires_at
        timestamptz consumed_at
        timestamptz created_at
    }
    SAVED_DISCOVERIES {
        uuid id PK
        uuid user_id FK
        varchar source
        varchar source_url
        varchar title
        jsonb snapshot
        timestamptz saved_at
    }
    SAVED_EVENTS {
        uuid id PK
        uuid user_id FK
        varchar source
        varchar event_key
        varchar event_name
        timestamptz starts_at
        jsonb snapshot
        timestamptz saved_at
    }
    CONVERSATIONS {
        uuid id PK
        uuid user_id FK
        varchar title
        timestamptz created_at
        timestamptz updated_at
    }
    MESSAGES {
        uuid id PK
        uuid conversation_id FK
        varchar role
        text content
        jsonb sources
        jsonb evidence
        timestamptz created_at
    }
    USER_PREFERENCES {
        uuid id PK
        uuid user_id FK
        integer schema_version
        jsonb settings
        timestamptz updated_at
    }
    PRIVACY_REQUESTS {
        uuid id PK
        uuid user_id FK
        varchar request_type
        varchar status
        timestamptz requested_at
        timestamptz completed_at
    }
    CONSENT_RECORDS {
        uuid id PK
        uuid user_id FK
        varchar purpose
        varchar decision
        varchar notice_version
        timestamptz recorded_at
        timestamptz withdrawn_at
    }
    SECURITY_AUDIT_EVENTS {
        uuid id PK
        uuid user_id FK
        varchar event_type
        jsonb metadata
        timestamptz occurred_at
    }
~~~

## 4. Data dictionary

### 3.1 users

One row per registered account.

| Column | PostgreSQL type | Rules / purpose |
|---|---|---|
| id | UUID | Primary key; generated server-side |
| email | VARCHAR(320) | Required; normalized before insert; unique |
| password_hash | TEXT | Required for password-based accounts; Argon2id encoded hash only |
| account_status | VARCHAR(24) | Required; constrained values such as pending_verification, active, disabled, deletion_pending |
| email_verified_at | TIMESTAMPTZ | Nullable until verified |
| created_at | TIMESTAMPTZ | Required, UTC |
| updated_at | TIMESTAMPTZ | Required, UTC |

Constraints:
- Unique index on normalized email.
- Do not store a separate plaintext or reversibly encrypted password.
- Avoid a permanent soft-delete row containing personal data. Deletion should remove/anonymize data through a controlled workflow, with only narrowly justified retention exceptions.

Email normalization must be consistently defined in application code; do not rely on inconsistent per-route normalization.

### 3.2 user_profiles

One-to-one optional profile extension.

| Column | Type | Rules / purpose |
|---|---|---|
| id | UUID | Primary key |
| user_id | UUID | Required, unique FK to users.id |
| display_name | VARCHAR(80) | Optional; validated length |
| created_at, updated_at | TIMESTAMPTZ | Required |

Use ON DELETE CASCADE for the profile row.

### 3.3 user_sessions

One row per issued server-side session.

| Column | Type | Rules / purpose |
|---|---|---|
| id | UUID | Primary key |
| user_id | UUID | Required FK to users.id |
| token_hash | VARCHAR(128) | Required, unique hash of a high-entropy opaque token |
| expires_at | TIMESTAMPTZ | Required |
| revoked_at | TIMESTAMPTZ | Nullable |
| created_at | TIMESTAMPTZ | Required |
| last_seen_at | TIMESTAMPTZ | Optional; update policy must avoid write amplification |

Indexes:
- Unique index on token_hash.
- Index on (user_id, expires_at) for account session management and cleanup.

Never store the raw cookie token. Rotate tokens after authentication/privilege changes and revoke on logout, password reset, and account deletion.

### 3.4 auth_tokens

Stores one-time email verification and password-reset token metadata.

| Column | Type | Rules / purpose |
|---|---|---|
| id | UUID | Primary key |
| user_id | UUID | Required FK to users.id |
| purpose | VARCHAR(32) | Constrained: email_verification or password_reset |
| token_hash | VARCHAR(128) | Required, unique |
| expires_at | TIMESTAMPTZ | Required |
| consumed_at | TIMESTAMPTZ | Nullable; set once |
| created_at | TIMESTAMPTZ | Required |

A token is valid only if its hash matches, purpose is correct, it has not expired, and consumed_at IS NULL. Raw tokens are delivered to the user and never persisted.

### 3.5 saved_discoveries

User-owned bookmark and minimal source snapshot.

| Column | Type | Rules / purpose |
|---|---|---|
| id | UUID | Primary key |
| user_id | UUID | Required FK to users.id |
| source | VARCHAR(16) | Constrained to known source identifiers, initially NASA or ESA |
| source_url | TEXT | Required canonical source URL |
| title | VARCHAR(500) | Required display snapshot |
| snapshot | JSONB | Optional bounded fields such as description, image URL, publication date and credit |
| saved_at | TIMESTAMPTZ | Required |

Constraints/indexes:
- Unique (user_id, source, source_url) to prevent duplicate bookmarks.
- Index (user_id, saved_at DESC) for account listing.
- Validate and bound snapshot size; do not blindly store arbitrary upstream payloads.

### 3.6 saved_events

User-owned astronomy event bookmark.

| Column | Type | Rules / purpose |
|---|---|---|
| id | UUID | Primary key |
| user_id | UUID | Required FK to users.id |
| source | VARCHAR(40) | Initially Astrovents |
| event_key | VARCHAR(255) | Stable application-generated identity for a source event |
| event_name | VARCHAR(300) | Required display snapshot |
| starts_at | TIMESTAMPTZ | Nullable if source supplies date-only data |
| snapshot | JSONB | Bounded description, URL, event type and source metadata |
| saved_at | TIMESTAMPTZ | Required |

Constraints/indexes:
- Unique (user_id, source, event_key).
- Index (user_id, starts_at) for chronological saved-event listing.
- The current ICS parser does not expose a stable UID in its normalized response. Before implementation, decide whether to extend event normalization to retain the provider UID or generate a deterministic key from source URL and event start time.

### 3.7 conversations

One user-owned investigation thread.

| Column | Type | Rules / purpose |
|---|---|---|
| id | UUID | Primary key |
| user_id | UUID | Required FK to users.id |
| title | VARCHAR(160) | Optional generated or user-editable title |
| created_at | TIMESTAMPTZ | Required |
| updated_at | TIMESTAMPTZ | Required; updated when a message is appended |

Indexes:
- (user_id, updated_at DESC, id) for pagination.
- Every conversation query must include the authenticated owner predicate.

### 3.8 messages

User and assistant turns within a conversation.

| Column | Type | Rules / purpose |
|---|---|---|
| id | UUID | Primary key |
| conversation_id | UUID | Required FK to conversations.id |
| role | VARCHAR(16) | Constrained to user or assistant for initial release |
| content | TEXT | Required; enforce request and storage limits |
| sources | JSONB | Optional bounded list of source references returned by ASTRA |
| evidence | JSONB | Optional bounded evidence snapshot needed to render the historical response |
| created_at | TIMESTAMPTZ | Required |

Indexes:
- (conversation_id, created_at, id) for ordered message retrieval.
- Consider a maximum message length and maximum evidence/source payload size.
- Do not store hidden chain-of-thought, provider credentials, or unnecessary internal prompts.
- Deleting a conversation cascades to its messages.

For persistence reliability, define whether a user message is committed before invoking the model and how failed generations are represented. Do not leave orphaned partial turns or falsely show an answer as saved when persistence failed.

### 3.9 user_preferences

One row per account for validated user-facing settings.

| Column | Type | Rules / purpose |
|---|---|---|
| id | UUID | Primary key |
| user_id | UUID | Required, unique FK |
| schema_version | INTEGER | Required, starts at 1 |
| settings | JSONB | Required, validated against application schema |
| updated_at | TIMESTAMPTZ | Required |

JSONB is used because preference keys may evolve, but every accepted key, type, default, and version must be defined in code. Do not allow arbitrary unvalidated settings.

### 3.10 privacy_requests

Tracks user requests for export, deletion, or other supported privacy actions.

| Column | Type | Rules / purpose |
|---|---|---|
| id | UUID | Primary key |
| user_id | UUID | Required FK while account exists; lifecycle must handle deletion |
| request_type | VARCHAR(24) | Constrained: export, deletion, correction |
| status | VARCHAR(24) | Constrained lifecycle such as requested, in_progress, completed, rejected |
| requested_at | TIMESTAMPTZ | Required |
| completed_at | TIMESTAMPTZ | Nullable |

Deletion requests require careful ordering: revoke sessions, verify the request, process user-owned data, and preserve only minimal request evidence if a documented lawful retention reason exists. Avoid retaining the deleted account's email or conversation content by default.

### 3.11 consent_records (conditional)

Use only for optional processing where consent is the selected legal basis; do not use this table to disguise necessary account processing as optional consent.

| Column | Type | Rules / purpose |
|---|---|---|
| id | UUID | Primary key |
| user_id | UUID | Required FK |
| purpose | VARCHAR(80) | Specific purpose identifier |
| decision | VARCHAR(16) | granted or denied |
| notice_version | VARCHAR(40) | Version of notice shown |
| recorded_at | TIMESTAMPTZ | Required |
| withdrawn_at | TIMESTAMPTZ | Nullable |

A new record should be appended when the choice changes; do not silently overwrite history. Define retention and deletion behavior with privacy review.

### 3.12 security_audit_events (recommended)

Minimal security-relevant event history, not a general-purpose activity tracker.

| Column | Type | Rules / purpose |
|---|---|---|
| id | UUID | Primary key |
| user_id | UUID | Nullable for unauthenticated events or after account deletion |
| event_type | VARCHAR(64) | Controlled event vocabulary |
| metadata | JSONB | Strict allowlist; no passwords, raw tokens, message bodies, or secrets |
| occurred_at | TIMESTAMPTZ | Required |

Define retention, access, and export/deletion treatment before enabling production collection. Avoid retaining raw IP addresses unless a security assessment justifies it.

## 5. Relationship and deletion policy

| Parent | Child | Relationship | Proposed delete behavior |
|---|---|---|---|
| users | user_profiles | 1:1 | Cascade |
| users | user_sessions | 1:N | Cascade/revoke immediately |
| users | auth_tokens | 1:N | Cascade |
| users | saved_discoveries | 1:N | Cascade |
| users | saved_events | 1:N | Cascade |
| users | conversations | 1:N | Cascade |
| conversations | messages | 1:N | Cascade |
| users | user_preferences | 1:1 | Cascade |
| users | privacy_requests | 1:N | Explicit lifecycle; retain minimal evidence only if justified |
| users | consent_records | 1:N | Explicit privacy-reviewed retention/deletion policy |
| users | security_audit_events | 1:N | Anonymize or retain minimal event evidence only where justified |

The database foreign-key action is not a substitute for the account-deletion service. Deletion must also revoke active sessions, invalidate one-time tokens, remove external user-linked data if later introduced, and report completion only after all required steps succeed.

## 6. Index and constraint baseline

At minimum:
- users(email) unique.
- user_sessions(token_hash) unique.
- user_sessions(user_id, expires_at).
- auth_tokens(token_hash) unique.
- auth_tokens(user_id, purpose, expires_at).
- saved_discoveries(user_id, source, source_url) unique.
- saved_discoveries(user_id, saved_at DESC).
- saved_events(user_id, source, event_key) unique.
- saved_events(user_id, starts_at).
- conversations(user_id, updated_at DESC, id).
- messages(conversation_id, created_at, id).
- user_profiles(user_id) unique.
- user_preferences(user_id) unique.
- privacy_requests(user_id, requested_at DESC).
- security_audit_events(user_id, occurred_at DESC) where applicable.

Use CHECK constraints for enumerated status/role values where appropriate. Prefer database constraints for invariants that must hold regardless of which application code path writes the row.

## 7. Transaction boundaries

- **Registration:** create user and verification token atomically; email delivery occurs after commit through a reliable delivery workflow.
- **Verification:** consume the token and verify the account atomically.
- **Login:** validate credentials, create session row, and issue cookie only after persistence succeeds.
- **Logout:** revoke the current session before clearing the cookie.
- **Message persistence:** define a reliable sequence for user turn, model response, and assistant turn; use transaction boundaries that preserve an honest history if generation fails.
- **Bookmark:** insert/delete under authenticated user scope; unique constraint resolves duplicate races.
- **Conversation deletion:** delete parent and messages atomically.
- **Account deletion:** use an idempotent workflow with explicit progress and failure handling; do not rely on one long request that may time out.

## 8. Managed PostgreSQL provider selection criteria

Provider has not been selected. Evaluate candidates using:
- Region and data residency options relevant to target users and legal obligations.
- PostgreSQL version, extensions, and connection limits.
- Connection pooling or pooler support for serverless/multi-worker hosting.
- Automated backups, point-in-time recovery, and tested restore process.
- TLS, network restrictions, private connectivity, role management, and audit capabilities.
- Data processing terms, subprocessors, breach notification, deletion/export capabilities.
- Pricing at expected storage, connection, backup, and egress levels.
- Operational simplicity and portability through standard PostgreSQL access, logical backups, and migrations.

Do not choose a provider solely because it offers a convenient authentication SDK; ASTRA's authentication design should remain owned and understood by the application unless a deliberate managed-identity decision is made.

## 9. Implementation notes and open questions

- Confirm provider and region before creating production credentials.
- Confirm email delivery provider and sender-domain verification.
- Confirm retention period for conversations and security events.
- Define a stable event identity from the Astrovents feed; current normalized event payload does not preserve a provider UID.
- Decide how generated conversation titles are produced and whether users can edit them.
- Decide whether the first release supports multiple sessions/device management UI.
- Define a privacy-reviewed policy for deletion evidence, consent records, and security logs.
- Define how anonymous public chat is rate-limited without collecting more personal data than necessary.

This document describes the logical design and the feature-branch implementation. It does not imply that a managed production database has been provisioned or that migrations have been applied.
