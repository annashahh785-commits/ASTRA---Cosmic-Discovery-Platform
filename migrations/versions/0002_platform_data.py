"""Add durable Discovery, Observatory and platform operations data.

Revision ID: 0002_platform_data
Revises: 0001_account_schema
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002_platform_data"
down_revision = "0001_account_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("content_sources",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("source_key", sa.String(80), nullable=False),
        sa.Column("display_name", sa.String(160), nullable=False),
        sa.Column("base_url", sa.Text()),
        sa.Column("status", sa.String(16), server_default="active", nullable=False),
        sa.Column("configuration", postgresql.JSONB(), server_default=sa.text("'{}'"), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("source_key", name="uq_content_sources_source_key"),
        sa.CheckConstraint("status IN ('active', 'paused', 'error')", name="ck_content_sources_status"))
    op.create_table("content_items",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("source_id", sa.Uuid(), sa.ForeignKey("content_sources.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("external_id", sa.String(512), nullable=False),
        sa.Column("canonical_url", sa.Text(), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("summary", sa.Text()),
        sa.Column("category", sa.String(100)),
        sa.Column("author", sa.String(200)),
        sa.Column("image_url", sa.Text()),
        sa.Column("media_type", sa.String(24), server_default="article", nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("content_status", sa.String(16), server_default="published", nullable=False),
        sa.Column("metadata", postgresql.JSONB(), server_default=sa.text("'{}'"), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("source_id", "external_id", name="uq_content_items_source_external"),
        sa.CheckConstraint("content_status IN ('published', 'draft', 'archived', 'removed')", name="ck_content_items_status"))
    op.create_index("ix_content_items_published", "content_items", ["published_at", "id"])
    op.create_index("ix_content_items_category_published", "content_items", ["category", "published_at"])
    op.create_table("content_interactions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content_id", sa.Uuid(), sa.ForeignKey("content_items.id", ondelete="CASCADE"), nullable=False),
        sa.Column("interaction_type", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("interaction_type IN ('like', 'bookmark', 'view')", name="ck_content_interaction_type"))
    op.create_index(
        "uq_content_interaction_user_content_type",
        "content_interactions",
        ["user_id", "content_id", "interaction_type"],
        unique=True,
        postgresql_where=sa.text("interaction_type IN ('like', 'bookmark')"),
        sqlite_where=sa.text("interaction_type IN ('like', 'bookmark')"),
    )
    op.create_index("ix_content_interactions_user_created", "content_interactions", ["user_id", "created_at"])
    op.create_index("ix_content_interactions_content_type", "content_interactions", ["content_id", "interaction_type"])
    op.create_table("user_interests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("interest_key", sa.String(100), nullable=False),
        sa.Column("weight", sa.Numeric(5, 4), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("user_id", "interest_key", name="uq_user_interests_user_key"))
    op.create_index("ix_user_interests_key", "user_interests", ["interest_key"])
    op.create_table("astronomy_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("source_key", sa.String(80), nullable=False),
        sa.Column("external_id", sa.String(512), nullable=False),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("event_type", sa.String(100)),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True)),
        sa.Column("source_url", sa.Text()),
        sa.Column("metadata", postgresql.JSONB(), server_default=sa.text("'{}'"), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("source_key", "external_id", name="uq_astronomy_events_source_external"))
    op.create_index("ix_astronomy_events_starts", "astronomy_events", ["starts_at"])
    op.create_table("astronomy_observations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("observation_kind", sa.String(64), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("latitude", sa.Numeric(9, 6)),
        sa.Column("longitude", sa.Numeric(9, 6)),
        sa.Column("location_label", sa.String(160)),
        sa.Column("provider", sa.String(100), nullable=False),
        sa.Column("values", postgresql.JSONB(), server_default=sa.text("'{}'"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False))
    op.create_index("ix_astronomy_observations_kind_observed", "astronomy_observations", ["observation_kind", "observed_at"])
    op.create_index("ix_astronomy_observations_location_observed", "astronomy_observations", ["latitude", "longitude", "observed_at"])
    op.create_table("data_sync_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("source_key", sa.String(80), nullable=False),
        sa.Column("status", sa.String(16), server_default="running", nullable=False),
        sa.Column("records_seen", sa.Integer(), server_default="0", nullable=False),
        sa.Column("records_created", sa.Integer(), server_default="0", nullable=False),
        sa.Column("records_updated", sa.Integer(), server_default="0", nullable=False),
        sa.Column("safe_error_code", sa.String(80)),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("status IN ('running', 'succeeded', 'failed', 'partial')", name="ck_data_sync_runs_status"))
    op.create_index("ix_data_sync_runs_source_started", "data_sync_runs", ["source_key", "started_at"])
    op.create_table("user_notifications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("notification_type", sa.String(64), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.Text()),
        sa.Column("payload", postgresql.JSONB(), server_default=sa.text("'{}'"), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False))
    op.create_index("ix_user_notifications_user_created", "user_notifications", ["user_id", "created_at"])
    op.create_index("ix_user_notifications_user_read", "user_notifications", ["user_id", "read_at"])
    op.create_table("background_jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("job_type", sa.String(100), nullable=False),
        sa.Column("status", sa.String(16), server_default="queued", nullable=False),
        sa.Column("payload", postgresql.JSONB(), server_default=sa.text("'{}'"), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')", name="ck_background_jobs_status"))
    op.create_index("ix_background_jobs_status_created", "background_jobs", ["status", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_background_jobs_status_created", table_name="background_jobs")
    op.drop_table("background_jobs")
    op.drop_index("ix_user_notifications_user_read", table_name="user_notifications")
    op.drop_index("ix_user_notifications_user_created", table_name="user_notifications")
    op.drop_table("user_notifications")
    op.drop_index("ix_data_sync_runs_source_started", table_name="data_sync_runs")
    op.drop_table("data_sync_runs")
    op.drop_index("ix_astronomy_observations_location_observed", table_name="astronomy_observations")
    op.drop_index("ix_astronomy_observations_kind_observed", table_name="astronomy_observations")
    op.drop_table("astronomy_observations")
    op.drop_index("ix_astronomy_events_starts", table_name="astronomy_events")
    op.drop_table("astronomy_events")
    op.drop_index("ix_user_interests_key", table_name="user_interests")
    op.drop_table("user_interests")
    op.drop_index("ix_content_interactions_content_type", table_name="content_interactions")
    op.drop_index("ix_content_interactions_user_created", table_name="content_interactions")
    op.drop_index("uq_content_interaction_user_content_type", table_name="content_interactions")
    op.drop_table("content_interactions")
    op.drop_index("ix_content_items_category_published", table_name="content_items")
    op.drop_index("ix_content_items_published", table_name="content_items")
    op.drop_table("content_items")
    op.drop_table("content_sources")
