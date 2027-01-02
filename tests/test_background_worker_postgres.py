"""Opt-in PostgreSQL integration checks for the worker migrations.

Set ASTRA_TEST_DATABASE_URL to a disposable, empty PostgreSQL database whose
name contains 'test'. This test runs the complete Alembic upgrade to head.
"""

import os
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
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
    command.upgrade(config, "0004_background_job_runtime")

    engine = create_engine(database_url)
    legacy_job_id = uuid4()
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO background_jobs "
                    "(id, job_type, status, payload, attempts) "
                    "VALUES (:id, 'discovery.sync', 'running', '{}'::jsonb, 3)"
                ),
                {"id": legacy_job_id},
            )

        command.upgrade(config, "head")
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

        legacy = connectionless = None
        with engine.connect() as connection:
            legacy = connection.execute(
                text(
                    "SELECT status, attempts, locked_by, locked_until "
                    "FROM background_jobs WHERE id = :id"
                ),
                {"id": legacy_job_id},
            ).mappings().one()
        assert legacy["status"] == "queued"
        assert legacy["attempts"] == 0
        assert legacy["locked_by"] is None
        assert legacy["locked_until"] is None
    finally:
        engine.dispose()


@pytest.mark.skipif(
    not os.getenv("ASTRA_TEST_DATABASE_URL"),
    reason="ASTRA_TEST_DATABASE_URL must point to a disposable PostgreSQL test database",
)
def test_postgres_workers_claim_distinct_jobs_concurrently(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from uuid import uuid4

    from sqlalchemy import delete
    from sqlalchemy.orm import sessionmaker

    import app.worker.run as worker_module
    from app.models.platform import BackgroundJob

    database_url = os.environ["ASTRA_TEST_DATABASE_URL"]
    parsed = make_url(database_url)
    if parsed.get_backend_name() != "postgresql" or "test" not in (parsed.database or "").lower():
        pytest.fail("Refusing to run worker concurrency test outside a disposable PostgreSQL test database")

    engine = create_engine(database_url, pool_size=5, max_overflow=0)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    monkeypatch.setattr(worker_module, "get_session_factory", lambda: factory)
    try:
        with factory.begin() as db:
            db.execute(delete(BackgroundJob).where(BackgroundJob.job_type == "discovery.sync"))
            first_id, second_id = uuid4(), uuid4()
            db.add_all([
                BackgroundJob(
                    id=first_id,
                    job_type="discovery.sync",
                    status="queued",
                    payload={"source": "NASA"},
                ),
                BackgroundJob(
                    id=second_id,
                    job_type="discovery.sync",
                    status="queued",
                    payload={"source": "ESA"},
                ),
            ])

        with ThreadPoolExecutor(max_workers=2) as pool:
            claims = list(pool.map(
                lambda worker_id: worker_module.claim_one_job(worker_id, lease_seconds=120),
                ["postgres-worker-a", "postgres-worker-b"],
            ))

        assert all(claim is not None for claim in claims)
        assert {claim["id"] for claim in claims} == {first_id, second_id}
        assert len({claim["lease_token"] for claim in claims}) == 2
    finally:
        engine.dispose()
