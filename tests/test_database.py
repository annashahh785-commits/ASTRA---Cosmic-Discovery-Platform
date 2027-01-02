"""Tests for ASTRA's SQLAlchemy database foundation."""

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.engine import make_url

from app.database.base import Base
from app.database.session import build_engine, get_database_url
import app.models  # noqa: F401 — ensure all tables are registered before metadata checks


def test_database_url_is_required(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="DATABASE_URL is not configured"):
        get_database_url()


def test_postgres_url_is_normalized_to_psycopg(monkeypatch):
    monkeypatch.setenv("ASTRA_ENVIRONMENT", "production")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://user:password@localhost:5432/astra",
    )
    parsed = make_url(get_database_url())
    assert parsed.drivername == "postgresql+psycopg"
    assert parsed.query["sslmode"] == "require"


def test_postgres_url_preserves_explicit_stronger_tls_mode(monkeypatch):
    monkeypatch.setenv("ASTRA_ENVIRONMENT", "production")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://user:password@db.example:5432/astra?sslmode=verify-full",
    )
    assert make_url(get_database_url()).query["sslmode"] == "verify-full"


def test_engine_connects_and_executes_sqlite_test_database():
    engine = build_engine("sqlite+pysqlite:///:memory:")
    try:
        with engine.connect() as connection:
            assert connection.execute(text("SELECT 1")).scalar_one() == 1
    finally:
        engine.dispose()


def test_base_is_sqlalchemy_declarative_base():
    assert hasattr(Base, "metadata")


def test_all_account_models_create_tables_in_isolated_sqlite_database():
    engine = build_engine("sqlite+pysqlite:///:memory:")
    try:
        Base.metadata.create_all(engine)
        table_names = set(inspect(engine).get_table_names())
        assert table_names == {
            "users",
            "user_profiles",
            "user_sessions",
            "auth_tokens",
            "saved_discoveries",
            "saved_events",
            "conversations",
            "messages",
            "user_preferences",
            "privacy_requests",
            "consent_records",
            "security_audit_events",
            "content_sources",
            "content_items",
            "content_interactions",
            "user_interests",
            "astronomy_events",
            "astronomy_observations",
            "data_sync_runs",
            "user_notifications",
            "background_jobs",
            "knowledge_documents",
            "knowledge_chunks",
        }
    finally:
        engine.dispose()


def test_development_postgres_url_does_not_force_tls(monkeypatch):
    monkeypatch.setenv("ASTRA_ENVIRONMENT", "development")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://user:password@localhost:5432/astra",
    )
    parsed = make_url(get_database_url())
    assert parsed.drivername == "postgresql+psycopg"
    assert "sslmode" not in parsed.query


def test_database_engine_rejects_vercel_runtime(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    with pytest.raises(RuntimeError, match="not supported on Vercel"):
        build_engine("sqlite+pysqlite:///:memory:")
