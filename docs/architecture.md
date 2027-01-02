# ASTRA — System Architecture

## 1. Purpose and scope

ASTRA is a public astronomy discovery and AI-assisted scientific investigation platform. Its product domain is astronomy and space science; astrology is out of scope.

This document distinguishes the implementation observed on the current feature branch from the target architecture for account and persistence capabilities.

## 2. Architectural approach

ASTRA currently follows a modular monolith approach:
- One FastAPI application hosts the backend API.
- Domain code is grouped into discovery, knowledge retrieval, and scientific investigation modules.
- The browser frontend is a static HTML/CSS/JavaScript application.
- External scientific and model providers are accessed by backend services.

A modular monolith remains the recommended architecture for the next stage. Authentication, user data, saved content, conversation history, and privacy workflows should be added as bounded modules inside the existing backend before considering independently deployed services.

## 3. Current runtime components

### Browser frontend

Location: frontend-claude/ASTRA_NASA_frontend/

The frontend renders the public experience, calls GET /discover and GET /events, and retains the WebSocket chat path for public sessions. When the account CSRF cookie is present, the adapter uses HTTP /chat so authenticated turns can be persisted and the returned conversation ID reused. Account registration, login, history, saved-item, and preference screens are not yet implemented.

No frontend redesign is part of this database foundation work unless separately approved.

### FastAPI application and routes

Locations: app/main.py and app/api/routes/

Observed endpoints:
- GET /health — basic application health response.
- GET /discover — NASA/ESA discovery feed with source and limit filters.
- GET /events — astronomy calendar feed backed by persisted PostgreSQL records and the shared event-ingestion service.
- POST /chat — one-request scientific investigation.
- WS /ws/chat — accepts multiple investigation questions on one WebSocket connection.

The events endpoint is isolated in app/api/routes/events.py. Parsing, provider retrieval and transactional persistence live in app/modules/events/service.py and are shared by the API and background worker. API routes are registered before the static frontend catch-all mount.

### Discovery module

Location: app/modules/discovery/

The discovery service retrieves NASA and ESA content independently, normalizes returned items into a shared Pydantic schema, sorts by date, and supports source filtering. Provider results are fetched at request time; the inspected implementation does not persist a discovery catalogue in a relational database.

### Knowledge and investigation modules

Locations: app/modules/knowledge/ and app/modules/mystery/

The investigation service loads curated astronomy documents, splits them into chunks, creates a local BM25 retriever, and invokes the investigation chain.

Important implementation distinction:
- The active get_investigation_chain() path calls index_knowledge_base() and create_retriever(); the retriever is BM25-based.
- Chroma integration and embedding code exist in the repository, but the inspected active investigation path does not call create_vector_store().
- ChromaDB must not be described as the active runtime retrieval store without a separate implementation change and verification.

The database work must not alter the RAG retrieval implementation.

### Existing persistence

The feature branch now contains SQLAlchemy account models, an Alembic initial schema migration, lazy database engine/session lifecycle, cookie-based authentication, and owner-scoped account data endpoints. Managed PostgreSQL provisioning and migration execution remain pending. The astronomy events cache is still process-local and is not durable storage.

## 4. Target product architecture

The target remains a modular monolith with these backend modules:

| Module | Responsibility |
|---|---|
| API | HTTP and WebSocket transport, request/response validation |
| Authentication | Registration, verification, login, logout, password reset, sessions |
| Users | Account status and profile management |
| Discovery | Public NASA/ESA discovery retrieval |
| Events | Public astronomy calendar retrieval |
| Investigation | AI question answering and evidence retrieval |
| Conversations | User-owned conversation and message history |
| Saved content | User bookmarks for discoveries and events |
| Preferences | User-controlled personalization settings |
| Privacy | Data export, correction/deletion workflows, applicable consent records |
| Database | SQLAlchemy engine/session lifecycle and transaction boundary |
| Security | Rate limits, security events, authorization dependencies and secret handling |

### Storage responsibilities

Managed PostgreSQL is the system of record for identity, sessions, profiles, preferences, saved items, conversations, messages, privacy requests, and applicable consent/security records.

The current BM25 scientific retrieval path remains independent of PostgreSQL. If a vector store is activated in a future change, its scientific corpus and embeddings remain separate from personal account data.

### Public and authenticated access

Public visitors can browse discovery feeds, events, and public science content without registering. Public investigation access remains subject to abuse controls and provider cost limits.

Authentication is required for personal features such as saved items, persistent conversation history, and profile/preferences management. Every read or write of private records must be scoped to the authenticated owner on the server; a client-supplied user ID is never an authorization mechanism.

Authenticated HTTP chat turns are now saved automatically to a conversation owned by the signed-in user; the first turn creates the conversation and returns its ID for subsequent turns. Anonymous chat is not associated with an account or persisted as user history. The WebSocket route remains the public real-time path and does not persist account data. This behavior must be reflected in the UI and privacy notice before release.

## 5. Data flows

### Public discovery

1. Browser requests discovery or events.
2. FastAPI validates query parameters.
3. A domain service retrieves and normalizes upstream data.
4. The response is returned without requiring an account.
5. Existing in-process caching remains an operational cache, not the source of truth for user data.

### Scientific investigation

1. Browser sends a question over WebSocket or HTTP fallback.
2. FastAPI validates the question.
3. The investigation service retrieves relevant local astronomy evidence.
4. The model chain produces an answer, sources, and evidence.
5. The response is returned.
6. In the target authenticated flow, the user message and assistant response are persisted under an owned conversation with explicit transaction and failure handling.

### Account and saved-content flow

1. User registers with an email and password.
2. Password is hashed using Argon2id before storage.
3. Email verification is completed before enabling account capabilities that require a verified address.
4. Login creates a high-entropy opaque session token; only its hash is stored in PostgreSQL.
5. The browser receives the session in a secure cookie.
6. Server-side authorization resolves the user from the session and checks ownership for each private resource.

## 6. Security and privacy architecture

Baseline controls for the account-enabled release:
- Argon2id password hashing with maintained library defaults and a rehash policy.
- Opaque, high-entropy session and one-time token values; store hashes, not raw values.
- HttpOnly, Secure cookies in production and an intentional SameSite policy.
- CSRF protection for cookie-authenticated state-changing requests.
- Exact allowed origins; no wildcard credentialed CORS.
- Rate limiting and abuse controls for registration, login, reset, verification, public chat, and WebSockets.
- Server-side ownership checks on every private resource.
- Parameterized ORM/database access and constrained database roles.
- TLS for application-to-database connections.
- Secrets outside source control; redact all provider credentials from logs and client errors.
- Tested backups and restoration, migration review, and security-event monitoring.
- Defined retention and deletion workflows for account, session, token, and conversation data.

GDPR applicability and other privacy obligations depend on ASTRA's users, establishment, targeting, processing activities, and providers. Implementing technical controls does not by itself establish legal compliance. A privacy notice, records of processing, processor review, lawful-basis assessment, transfer assessment where relevant, and qualified legal review are required before making a compliance claim.

## 7. Database design principles

- PostgreSQL is the relational source of truth for account-owned data.
- Use UUID primary keys for application entities.
- Normalize core identity and relationship data; use JSONB only for bounded, versioned preference or provider snapshot fields where justified.
- Use foreign keys, unique constraints, check constraints, and indexes to enforce invariants.
- Store timestamps in UTC using timezone-aware database types.
- Use explicit transaction boundaries for multi-record operations.
- Apply cascading deletion intentionally to user-owned data; document any legally required retention exceptions.
- Do not store passwords, raw session tokens, raw reset tokens, or unnecessary sensitive personal data.
- Do not duplicate the full NASA/ESA catalogue into PostgreSQL merely to support bookmarks; store a minimal useful snapshot and canonical source reference.

See product-requirements.md and database-design.md for the requirements and proposed logical schema.

## 8. Known risks and audit findings

1. Relational models, initial migration, authentication, account-owned saved content, preferences, conversation CRUD, JSON export, and account deletion now exist on the feature branch; no managed database has been provisioned or migrated.
2. Authenticated HTTP chat persistence is implemented, but authenticated WebSocket persistence is intentionally not implemented; the browser adapter routes sessions with the account CSRF cookie through HTTP.
3. The frontend adapter supports the persistence-aware HTTP chat path, but registration/login, account history, saved-content, and preference screens are not yet implemented.
4. Public chat, WebSocket, and account endpoints need distributed rate limiting, connection limits, and abuse monitoring before broad launch.
5. The chat error diagnostic currently redacts Hugging Face tokens only; other provider credentials, including Groq, are not covered by the current redaction list. Client-facing diagnostics should be replaced with safe generic errors and server-side correlation IDs.
6. The events catalogue is persisted in PostgreSQL and stale refreshes are queued through the durable background-job ledger. Process-local caching is no longer the source of truth for the events endpoint.
7. The previous architecture document described several implemented features as pending and described the active RAG stack inaccurately; this document corrects those descriptions based on the audited code path.
8. Chroma and embedding modules exist, but the active investigation chain currently uses BM25. Their future operational role must be decided separately.

## 9. Delivery sequence

1. Complete and approve product requirements, data dictionary, and ERD.
2. Select a managed PostgreSQL provider after evaluating region, backups, connection pooling, access controls, pricing, and data-processing terms.
3. Add SQLAlchemy, Alembic, configuration, engine/session lifecycle, and health checks.
4. Complete identity and secure-session testing and configure email delivery.
5. Connect account screens and saved-content/preferences endpoints to the frontend.
6. Build the account screens and connect saved-content, preferences, conversation history, export, and deletion controls to the existing APIs.
7. Review export/deletion semantics, retention, correction, and applicable consent workflows.
8. Complete distributed rate limiting, database provisioning, security testing, restore testing, monitoring, and launch review.

No production deployment, merge, frontend redesign, or provider selection is implied by this architecture document.
