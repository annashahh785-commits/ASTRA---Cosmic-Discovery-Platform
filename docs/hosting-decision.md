# ASTRA — Managed PostgreSQL Hosting Decision

**Status:** Recommended provider; provisioning pending account/budget approval  
**Decision scope:** Relational PostgreSQL for ASTRA's FastAPI modular monolith

## Decision

Use **Neon Postgres**, with the initial project in **AWS Asia Pacific (Singapore)**, provided the FastAPI API can be deployed in or near Singapore. Keep ASTRA's data access on standard PostgreSQL/SQLAlchemy and do not couple application authentication to a provider-specific auth SDK.

Neon is the preferred first option because ASTRA needs managed PostgreSQL rather than a complete backend-as-a-service, its SQLAlchemy integration uses a normal PostgreSQL connection, and its usage-based Launch plan allows the project to start small and scale with actual demand.

## Why Singapore

ASTRA's initial audience includes users in Pakistan and the wider Asia region. Singapore is a practical regional location supported by the managed database and the existing Render hosting options. Database placement should be optimized primarily for the API server, not the browser. Before production provisioning, confirm the actual API hosting region and keep the API and database in the same region where possible.

Do not infer the current Render service region from render.yaml: the file currently does not set one. A Render region change for an existing service/database may require creating a replacement service and migrating configuration.

## Alternatives considered

| Provider | Advantages | Trade-offs | Assessment |
|---|---|---|---|
| Neon | Standard PostgreSQL; SQLAlchemy integration; usage-based paid tier; Singapore available | Free tier scales to zero and has limited recovery history; paid tiers differ in SLA/security features | Preferred for ASTRA's provider-neutral FastAPI backend |
| Supabase | Managed PostgreSQL; Mumbai and Singapore regions; integrated backups and optional platform features | Free projects can pause after inactivity; Pro starts at a fixed monthly price; extra BaaS features are unnecessary for this architecture | Strong alternative if Mumbai placement or integrated platform features become important |
| Render Postgres | Convenient when API is hosted on Render; Singapore region; straightforward service-to-database deployment | Paid compute and storage costs; ties database placement to Render topology | Consider if Render becomes the long-term API host and operational simplicity outweighs portability |

## Plan and operational policy

- Use a free Neon project only for development and schema validation.
- Do not launch user accounts on a free database tier without reviewing suspension, recovery, backup, support, and availability limitations.
- Before real public users depend on ASTRA, select a paid plan whose recovery and support guarantees meet the launch risk.
- Configure a pooled application connection string and keep a separate direct connection string for migrations/administration where the provider recommends it.
- Require TLS, least-privilege database credentials, backups, restore drills, and monitoring.
- Do not commit any connection string or provider API key.

## Provisioning gate

No Neon project has been created by this decision. Creating a managed database requires the owner's explicit action/account authorization and may create recurring charges. The code remains provider-neutral; DATABASE_URL is the only application-specific connection setting.

Before provisioning, confirm:
1. The backend's intended production hosting provider and region.
2. Whether the initial database is development-only or will serve real public accounts.
3. The acceptable monthly database budget and paid-plan threshold.

## References

- Neon plans: https://neon.com/docs/introduction/plans
- Neon SQLAlchemy guide: https://neon.com/docs/guides/sqlalchemy
- Supabase regions: https://supabase.com/docs/guides/platform/regions
- Supabase pricing: https://supabase.com/pricing
- Render regions: https://render.com/docs/regions
- Render PostgreSQL: https://render.com/hosting/postgresql
