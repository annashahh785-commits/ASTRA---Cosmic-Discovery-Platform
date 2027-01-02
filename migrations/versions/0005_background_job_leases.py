"""Add PostgreSQL worker lease fields to background jobs.

Revision ID: 0005_background_job_leases
Revises: 0004_background_job_runtime
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_background_job_leases"
down_revision = "0004_background_job_runtime"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("background_jobs", sa.Column("locked_by", sa.String(160), nullable=True))
    op.add_column("background_jobs", sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True))
    op.create_index(
        "ix_background_jobs_claim",
        "background_jobs",
        ["status", "available_at", "created_at"],
    )
    # No worker consumed legacy "running" rows before lease semantics existed.
    # Requeue them so the new worker can safely process them.
    op.execute(
        "UPDATE background_jobs "
        "SET status = 'queued', attempts = 0, locked_by = NULL, locked_until = NULL "
        "WHERE status = 'running'"
    )


def downgrade() -> None:
    op.drop_index("ix_background_jobs_claim", table_name="background_jobs")
    op.drop_column("background_jobs", "locked_until")
    op.drop_column("background_jobs", "locked_by")
