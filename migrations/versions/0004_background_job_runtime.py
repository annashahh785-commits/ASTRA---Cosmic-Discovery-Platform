"""Add operational lifecycle fields to durable background jobs.

Revision ID: 0004_background_job_runtime
Revises: 0003_knowledge_store
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_background_job_runtime"
down_revision = "0003_knowledge_store"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("background_jobs", sa.Column("dedupe_key", sa.String(160), nullable=True))
    op.add_column("background_jobs", sa.Column("last_error_code", sa.String(80), nullable=True))
    op.add_column("background_jobs", sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False))
    op.create_check_constraint(
        "ck_background_jobs_attempts_nonnegative",
        "background_jobs",
        "attempts >= 0",
    )
    op.create_index("ix_background_jobs_dedupe_key", "background_jobs", ["dedupe_key"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_background_jobs_dedupe_key", table_name="background_jobs")
    op.drop_constraint("ck_background_jobs_attempts_nonnegative", "background_jobs", type_="check")
    op.drop_column("background_jobs", "updated_at")
    op.drop_column("background_jobs", "last_error_code")
    op.drop_column("background_jobs", "dedupe_key")
