"""Tests for ASTRA's supported backend deployment targets."""

import pytest

from app.core.deployment import assert_backend_host_supported


def test_backend_runtime_rejects_vercel_marker(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("VERCEL_ENV", raising=False)
    with pytest.raises(RuntimeError, match="not supported on Vercel"):
        assert_backend_host_supported()


def test_backend_runtime_rejects_vercel_environment_marker(monkeypatch):
    monkeypatch.delenv("VERCEL", raising=False)
    monkeypatch.setenv("VERCEL_ENV", "production")
    with pytest.raises(RuntimeError, match="not supported on Vercel"):
        assert_backend_host_supported()


def test_backend_runtime_allows_external_host(monkeypatch):
    monkeypatch.delenv("VERCEL", raising=False)
    monkeypatch.delenv("VERCEL_ENV", raising=False)
    assert_backend_host_supported()
