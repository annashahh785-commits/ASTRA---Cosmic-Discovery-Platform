# ASTRA — Product Requirements for Accounts and Personal Data

**Status:** Phase 1 draft for engineering review  
**Product access model:** Public-first  
**Relational database:** Managed PostgreSQL (provider not selected)  
**Architecture:** FastAPI modular monolith

## 1. Product objective

Introduce optional user accounts and personal features to ASTRA without putting the public discovery experience behind a registration wall or disrupting the existing astronomy discovery and investigation experience.

The system must be designed for real users: private data ownership, secure authentication, predictable deletion, transparent data handling, and operational recovery are core requirements.

## 2. Product principles

1. Public science content remains accessible without registration.
2. Registration unlocks personal value; it is not a gate for basic browsing.
3. Collect only data needed to provide a clearly described feature.
4. The server, not the browser, determines the authenticated user's identity.
5. Users can understand, access, export, correct, and delete their personal data through documented processes.
6. Scientific retrieval data and personal account data have separate storage responsibilities.
7. No privacy or regulatory compliance claim is made solely because features in this document are implemented.

## 3. User classes

| User class | Capabilities |
|---|---|
| Anonymous visitor | Browse discoveries, science pages, and events; use public investigation subject to rate limits |
| Registered user | Public capabilities plus profile, saved items, preferences, and persistent investigation history |
| Operator/admin | Operational support and narrowly scoped support actions, only after an admin workflow and authorization policy are designed |

An admin role and admin UI are not part of the first account milestone. Never grant administrative access based on a client-provided flag or email string.

## 4. Functional requirements

### 4.1 Public experience

- **PUB-01:** Visitors can browse public discovery feeds without an account.
- **PUB-02:** Visitors can view public astronomy events without an account.
- **PUB-03:** Public API routes must not expose account records or private content.
- **PUB-04:** Public investigation endpoints must have request, connection, concurrency, and cost controls.
- **PUB-05:** Anonymous chat is not saved as a registered user's history.

### 4.2 Registration and identity

- **AUTH-01:** A visitor can register with an email address and password.
- **AUTH-02:** Email addresses are normalized consistently and protected by a database uniqueness constraint.
- **AUTH-03:** Passwords are hashed with Argon2id; plaintext passwords are never stored or logged.
- **AUTH-04:** Verification links use high-entropy, single-use, expiring tokens; only token hashes are persisted.
- **AUTH-05:** Unverified accounts have explicitly defined restrictions and can request a new verification email subject to rate limits.
- **AUTH-06:** Login errors do not reveal whether an email address is registered.
- **AUTH-07:** Logout revokes the active server-side session.
- **AUTH-08:** Password reset uses single-use, expiring tokens and invalidates relevant sessions after a successful reset.
- **AUTH-09:** Password reset and account deletion revoke all sessions. Session listing/revocation UI can follow in a later security-settings milestone.
- **AUTH-10:** Session cookies are HttpOnly, Secure in production, and use a deliberate SameSite policy. Cookie-authenticated state-changing routes require CSRF protection.

### 4.3 Profile and preferences

- **USER-01:** A user can set and update a display name.
- **USER-02:** A user can update supported preferences.
- **USER-03:** Preferences have documented keys, validation, defaults, and a schema version; arbitrary client JSON is not accepted without validation.

### 4.4 Saved content

- **SAVE-01:** A registered user can save and remove a discovery.
- **SAVE-02:** A registered user can save and remove an astronomy event.
- **SAVE-03:** Saved records retain a canonical source reference and a minimal display snapshot so a bookmark remains understandable if an upstream feed changes.
- **SAVE-04:** Duplicate saves by the same user are prevented by a unique constraint.
- **SAVE-05:** A user can access only their own saved records.

### 4.5 Investigation history

- **CHAT-01:** Authenticated conversations are automatically saved to the owning user's account in the account-enabled release.
- **CHAT-02:** User messages and ASTRA responses are associated with one conversation.
- **CHAT-03:** Source and evidence references needed to render historical responses are stored as bounded structured snapshots.
- **CHAT-04:** A user can list, open, and delete their own conversations.
- **CHAT-05:** Deleting a conversation deletes its messages and associated stored response snapshots.
- **CHAT-06:** Anonymous conversations are not persisted as account history.
- **CHAT-07:** Retention rules for stored conversations are disclosed and implemented; the default is user-controlled deletion, with no indefinite-retention promise until a retention policy is approved.

### 4.6 Privacy and account lifecycle

- **PRIV-01:** A user can request an export of personal data associated with their account.
- **PRIV-02:** A user can correct profile/account information through authenticated settings.
- **PRIV-03:** A user can request account deletion after re-authentication or another appropriate verification step.
- **PRIV-04:** Account deletion revokes sessions and removes or irreversibly anonymizes associated personal data, subject to documented legal/security retention exceptions.
- **PRIV-05:** Privacy requests have status and completion timestamps; internal notes must not become a store for unnecessary sensitive information.
- **PRIV-06:** Optional purposes such as marketing or non-essential analytics use separate, purpose-specific consent records where consent is the selected legal basis. Necessary account processing must not be mislabeled as consent.
- **PRIV-07:** The privacy notice explains categories, purposes, legal bases where applicable, recipients/processors, retention, transfers, and how users exercise rights.

## 5. Non-functional requirements

### Security
- Argon2id password hashing.
- Hashed session and one-time token storage.
- CSRF protection for cookie-based authentication.
- Rate limiting and abuse detection.
- Ownership checks on every private resource.
- Strict CORS allowlist; credentialed CORS must never use wildcard origins.
- Secrets are not committed to Git or returned in API diagnostics.
- Security events are logged with data minimization.

### Reliability and operations
- Managed PostgreSQL with automated backups and point-in-time recovery where supported.
- Restore tests before public account launch.
- Alembic migrations are reviewed and tested against a production-like database.
- Application startup fails clearly when required database configuration is missing.
- Database connections are pooled with limits suitable for hosting platform and worker count.
- Health checks distinguish application liveness from database readiness.
- Production secrets and development credentials are separate.

### Performance and data integrity
- Index account lookups, ownership filters, and conversation pagination.
- Use cursor-based pagination for growing histories where appropriate.
- Enforce uniqueness and relationships in PostgreSQL, not only in Python.
- Use transactions for registration, message persistence, deletion, and other multi-step changes.
- Store UTC timestamps with timezone awareness.
- Define maximum lengths and payload sizes for messages, metadata, and preferences.

### Privacy
- Data minimization and purpose limitation.
- Documented retention and deletion behavior.
- Export and deletion workflows are tested end-to-end.
- Third-party AI/provider data handling is reviewed before storing or sending personal content.
- Avoid storing IP addresses or detailed device fingerprints unless justified, disclosed, access-controlled, and retained only as long as necessary.

## 6. Data categories and purpose

| Data category | Purpose | Proposed storage |
|---|---|---|
| Email address | Account identity, verification, essential account communication | PostgreSQL |
| Password hash | Verify password without storing plaintext | PostgreSQL |
| Session token hash | Server-side session lookup/revocation | PostgreSQL |
| Display name | Personal profile | PostgreSQL |
| Preferences | User-selected experience settings | PostgreSQL |
| Saved discovery/event snapshot | Personal bookmarks | PostgreSQL |
| Conversation/message content | Authenticated investigation history | PostgreSQL |
| Consent record | Evidence of a specific optional choice, when applicable | PostgreSQL |
| Privacy request metadata | Track export/deletion requests | PostgreSQL |
| Minimal security event metadata | Detect and investigate account abuse | PostgreSQL or approved log system with retention limits |

Do not collect date of birth, precise location, phone number, or unrelated profile attributes for the initial account release unless a documented feature requirement and privacy assessment justify them.

## 7. Acceptance criteria for Phase 1

- [x] Current implementation and target architecture are distinguished in documentation.
- [x] Public and authenticated capabilities are defined.
- [x] Account lifecycle and core security controls are specified.
- [x] Data categories and purposes are documented.
- [x] Proposed entities, relationships, constraints, and indexes are documented.
- [x] Conversation persistence behavior is defined.
- [x] Export, correction, deletion, retention, and consent requirements are defined.
- [ ] Managed PostgreSQL provider evaluation and selection.
- [x] No application code, production deployment, or frontend redesign is changed as part of this requirements-only phase.

## 8. Decisions still required before implementation

1. Managed PostgreSQL provider and deployment region.
2. Email delivery provider and sender/domain setup.
3. Production frontend/API hosting topology and cookie domain.
4. Approved retention periods for conversations and security events.
5. Privacy notice, legal basis, processor terms, and jurisdiction-specific review.
6. Whether non-essential analytics or marketing processing is planned.

These decisions must be made before production configuration and public account launch; they do not block drafting the logical schema.
