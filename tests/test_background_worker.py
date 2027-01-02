"""Tests for PostgreSQL-backed ASTRA worker queue semantics.

SQLite exercises the job lifecycle deterministically. Production concurrency
and Alembic migration behavior still require the PostgreSQL integration job.
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
import app.models  # noqa: F401
from app.models.platform import BackgroundJob
import app.worker.enqueue as enqueue_module
import app.worker.run as worker_module


def _session_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    return engine, factory


def test_scheduled_enqueue_is_deduplicated(monkeypatch):
    engine, factory = _session_factory()
    monkeypatch.setattr(enqueue_module, "get_session_factory", lambda: factory)
    try:
        first = enqueue_module.enqueue_discovery_sync(source="all", scheduled=True)
        second = enqueue_module.enqueue_discovery_sync(source="all", scheduled=True)
        assert first == second
        with factory() as db:
            jobs = db.scalars(select(BackgroundJob)).all()
            assert len(jobs) == 1
            assert jobs[0].status == "queued"
            assert jobs[0].payload == {"source": "all", "scheduled": True}
    finally:
        engine.dispose()


def test_worker_claims_job_and_sets_lease(monkeypatch):
    engine, factory = _session_factory()
    monkeypatch.setattr(worker_module, "get_session_factory", lambda: factory)
    job_id = uuid4()
    try:
        with factory.begin() as db:
            db.add(BackgroundJob(
                id=job_id,
                job_type="discovery.sync",
                status="queued",
                payload={"source": "NASA"},
            ))

        claimed = worker_module.claim_one_job("worker-test", lease_seconds=120)
        assert claimed is not None
        assert claimed["id"] == job_id
        assert claimed["attempts"] == 1
        with factory() as db:
            saved = db.get(BackgroundJob, job_id)
            assert saved.status == "running"
            assert saved.locked_by == claimed["lease_token"]
            assert saved.locked_until is not None
    finally:
        engine.dispose()


def test_expired_worker_lease_can_be_reclaimed(monkeypatch):
    engine, factory = _session_factory()
    monkeypatch.setattr(worker_module, "get_session_factory", lambda: factory)
    job_id = uuid4()
    try:
        with factory.begin() as db:
            db.add(BackgroundJob(
                id=job_id,
                job_type="discovery.sync",
                status="running",
                payload={"source": "ESA"},
                attempts=1,
                locked_by="dead-worker",
                locked_until=datetime.now(timezone.utc) - timedelta(seconds=1),
            ))

        claimed = worker_module.claim_one_job("replacement-worker", lease_seconds=120)
        assert claimed is not None
        assert claimed["id"] == job_id
        assert claimed["attempts"] == 2
        with factory() as db:
            saved = db.get(BackgroundJob, job_id)
            assert saved.status == "running"
            assert saved.locked_by == claimed["lease_token"]
    finally:
        engine.dispose()


def test_worker_only_finishes_job_owned_by_current_lease(monkeypatch):
    engine, factory = _session_factory()
    monkeypatch.setattr(worker_module, "get_session_factory", lambda: factory)
    job_id = uuid4()
    try:
        with factory.begin() as db:
            db.add(BackgroundJob(
                id=job_id,
                job_type="discovery.sync",
                status="running",
                payload={},
                locked_by="current-worker-token",
                locked_until=datetime.now(timezone.utc) + timedelta(minutes=2),
            ))

        worker_module._finish_job(job_id, "different-worker-token", status="succeeded")
        with factory() as db:
            assert db.get(BackgroundJob, job_id).status == "running"

        worker_module._finish_job(job_id, "current-worker-token", status="succeeded")
        with factory() as db:
            saved = db.get(BackgroundJob, job_id)
            assert saved.status == "succeeded"
            assert saved.locked_by is None
            assert saved.locked_until is None
            assert saved.finished_at is not None
    finally:
        engine.dispose()

def test_enqueue_claim_process_and_persist_job_end_to_end(monkeypatch):
    engine, factory = _session_factory()
    monkeypatch.setattr(enqueue_module, "get_session_factory", lambda: factory)
    monkeypatch.setattr(worker_module, "get_session_factory", lambda: factory)
    monkeypatch.setattr(worker_module, "get_discoveries", lambda limit, source: [object()])
    persisted = []
    monkeypatch.setattr(
        worker_module,
        "persist_discoveries",
        lambda db, items: persisted.append((db, len(items))),
    )
    try:
        job_id = enqueue_module.enqueue_discovery_sync(source="NASA")
        claimed = worker_module.claim_one_job("integration-worker", lease_seconds=120)
        assert claimed is not None
        assert claimed["id"] == job_id
        assert claimed["payload"]["source"] == "NASA"

        worker_module.process_job(claimed, "integration-worker")

        with factory() as db:
            saved = db.get(BackgroundJob, job_id)
            assert saved.status == "succeeded"
            assert saved.attempts == 1
            assert saved.finished_at is not None
            assert saved.locked_by is None
        assert len(persisted) == 1
        assert persisted[0][1] == 1
    finally:
        engine.dispose()

def test_expired_final_attempt_is_marked_failed(monkeypatch):
    engine, factory = _session_factory()
    monkeypatch.setattr(worker_module, "get_session_factory", lambda: factory)
    job_id = uuid4()
    try:
        with factory.begin() as db:
            db.add(BackgroundJob(
                id=job_id,
                job_type="discovery.sync",
                status="running",
                payload={},
                attempts=worker_module.MAX_ATTEMPTS,
                locked_by="crashed-worker:old-token",
                locked_until=datetime.now(timezone.utc) - timedelta(seconds=1),
            ))

        claimed = worker_module.claim_one_job("replacement-worker")
        assert claimed is None
        with factory() as db:
            saved = db.get(BackgroundJob, job_id)
            assert saved.status == "failed"
            assert saved.last_error_code == "worker_lease_exhausted"
            assert saved.locked_by is None
            assert saved.finished_at is not None
    finally:
        engine.dispose()

def test_expired_lease_owner_cannot_finalize_job(monkeypatch):
    engine, factory = _session_factory()
    monkeypatch.setattr(worker_module, "get_session_factory", lambda: factory)
    job_id = uuid4()
    try:
        with factory.begin() as db:
            db.add(BackgroundJob(
                id=job_id,
                job_type="discovery.sync",
                status="running",
                payload={},
                locked_by="expired-owner-token",
                locked_until=datetime.now(timezone.utc) - timedelta(seconds=1),
            ))

        worker_module._finish_job(job_id, "expired-owner-token", status="succeeded")
        with factory() as db:
            saved = db.get(BackgroundJob, job_id)
            assert saved.status == "running"
            assert saved.locked_by == "expired-owner-token"
    finally:
        engine.dispose()

def test_provider_failure_requeues_job_with_backoff(monkeypatch):
    engine, factory = _session_factory()
    monkeypatch.setattr(worker_module, "get_session_factory", lambda: factory)
    monkeypatch.setattr(
        worker_module,
        "get_discoveries",
        lambda limit, source: (_ for _ in ()).throw(worker_module.DiscoveryUnavailableError()),
    )
    job_id = uuid4()
    lease_token = "retry-worker:lease-token"
    try:
        with factory.begin() as db:
            db.add(BackgroundJob(
                id=job_id,
                job_type="discovery.sync",
                status="running",
                payload={"source": "all"},
                attempts=1,
                locked_by=lease_token,
                locked_until=datetime.now(timezone.utc) + timedelta(minutes=2),
            ))

        worker_module.process_job(
            {"id": job_id, "attempts": 1, "payload": {"source": "all"}, "lease_token": lease_token},
            "retry-worker",
        )

        with factory() as db:
            saved = db.get(BackgroundJob, job_id)
            assert saved.status == "queued"
            assert saved.last_error_code == "discovery_unavailable"
            assert saved.available_at > datetime.now(timezone.utc).replace(tzinfo=None)
            assert saved.locked_by is None
            assert saved.locked_until is None
            assert saved.finished_at is None
    finally:
        engine.dispose()


def test_provider_failure_on_final_attempt_marks_job_failed(monkeypatch):
    engine, factory = _session_factory()
    monkeypatch.setattr(worker_module, "get_session_factory", lambda: factory)
    monkeypatch.setattr(
        worker_module,
        "get_discoveries",
        lambda limit, source: (_ for _ in ()).throw(worker_module.DiscoveryUnavailableError()),
    )
    job_id = uuid4()
    lease_token = "final-worker:lease-token"
    try:
        with factory.begin() as db:
            db.add(BackgroundJob(
                id=job_id,
                job_type="discovery.sync",
                status="running",
                payload={"source": "all"},
                attempts=worker_module.MAX_ATTEMPTS,
                locked_by=lease_token,
                locked_until=datetime.now(timezone.utc) + timedelta(minutes=2),
            ))

        worker_module.process_job(
            {
                "id": job_id,
                "attempts": worker_module.MAX_ATTEMPTS,
                "payload": {"source": "all"},
                "lease_token": lease_token,
            },
            "final-worker",
        )

        with factory() as db:
            saved = db.get(BackgroundJob, job_id)
            assert saved.status == "failed"
            assert saved.last_error_code == "discovery_unavailable"
            assert saved.locked_by is None
            assert saved.locked_until is None
            assert saved.finished_at is not None
    finally:
        engine.dispose()

def test_worker_database_preflight_uses_database_session(monkeypatch):
    engine, factory = _session_factory()
    monkeypatch.setattr(worker_module, "get_session_factory", lambda: factory)
    try:
        worker_module.verify_database_connection()
    finally:
        engine.dispose()


def test_scheduled_event_enqueue_is_deduplicated(monkeypatch):
    engine, factory = _session_factory()
    monkeypatch.setattr(enqueue_module, "get_session_factory", lambda: factory)
    try:
        first = enqueue_module.enqueue_events_sync(scheduled=True)
        second = enqueue_module.enqueue_events_sync(scheduled=True)
        assert first == second
        with factory() as db:
            saved = db.get(BackgroundJob, first)
            assert saved.job_type == "events.sync"
            assert saved.payload == {"source": "astrovents"}
    finally:
        engine.dispose()


def test_worker_claim_returns_job_type(monkeypatch):
    engine, factory = _session_factory()
    monkeypatch.setattr(worker_module, "get_session_factory", lambda: factory)
    job_id = uuid4()
    try:
        with factory.begin() as db:
            db.add(BackgroundJob(
                id=job_id,
                job_type="events.sync",
                status="queued",
                payload={"source": "astrovents"},
            ))
        claimed = worker_module.claim_one_job("event-worker")
        assert claimed is not None
        assert claimed["job_type"] == "events.sync"
    finally:
        engine.dispose()


def test_worker_dispatches_events_sync_job(monkeypatch):
    engine, factory = _session_factory()
    monkeypatch.setattr(worker_module, "get_session_factory", lambda: factory)
    event_module = __import__("app.modules.events.service", fromlist=["fetch_events"])
    monkeypatch.setattr(event_module, "fetch_events", lambda: [{"name": "Test event"}])
    persisted = []
    monkeypatch.setattr(event_module, "persist_events", lambda db, items: persisted.extend(items))
    job_id = uuid4()
    lease_token = "events-worker:lease-token"
    try:
        with factory.begin() as db:
            db.add(BackgroundJob(
                id=job_id,
                job_type="events.sync",
                status="running",
                payload={"source": "astrovents"},
                attempts=1,
                locked_by=lease_token,
                locked_until=datetime.now(timezone.utc) + timedelta(minutes=2),
            ))
        worker_module.process_job({
            "id": job_id,
            "job_type": "events.sync",
            "attempts": 1,
            "payload": {"source": "astrovents"},
            "lease_token": lease_token,
        }, "events-worker")
        with factory() as db:
            saved = db.get(BackgroundJob, job_id)
            assert saved.status == "succeeded"
            assert saved.last_error_code is None
        assert persisted == [{"name": "Test event"}]
    finally:
        engine.dispose()
