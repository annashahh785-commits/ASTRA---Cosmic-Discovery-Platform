"""Opt-in PostgreSQL integration checks for the worker migrations.

Set ASTRA_TEST_DATABASE_URL to a disposable, empty PostgreSQL database whose
name contains 'test'. This test runs the complete Alembic upgrade to head.
"""

import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import make_url


@pytest.mark.skipif(
    not os.getenv("ASTRA_TEST_DATABASE_URL"),
    reason="ASTRA_TEST_DATABASE_URL must point to a disposable PostgreSQL test database",
)
def test_alembic_migrations_create_worker_lease_schema(monkeypatch):
    database_url = os.environ["ASTRA_TEST_DATABASE_URL"]
    parsed = make_url(database_url)
    if parsed.get_backend_name() != "postgresql":
        pytest.fail("ASTRA_TEST_DATABASE_URL must use PostgreSQL")
    if "test" not in (parsed.database or "").lower():
        pytest.fail("Refusing to migrate a database whose name does not contain 'test'")

    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("ASTRA_ENVIRONMENT", "development")

    config = Config("alembic.ini")
    command.upgrade(config, "head")

    engine = create_engine(database_url)
    try:
        inspector = inspect(engine)
        columns = {column["name"] for column in inspector.get_columns("background_jobs")}
        assert {
            "dedupe_key",
            "last_error_code",
            "updated_at",
            "locked_by",
            "locked_until",
        }.issubset(columns)
        indexes = {index["name"] for index in inspector.get_indexes("background_jobs")}
        assert "ix_background_jobs_claim" in indexes
        assert "ix_background_jobs_dedupe_key" in indexes
    finally:
        engine.dispose()
