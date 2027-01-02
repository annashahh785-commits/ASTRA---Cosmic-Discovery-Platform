"""Application-layer protection tests for private ASTRA conversation data."""
import pytest
from cryptography.fernet import Fernet

from app.security.data_protection import (
    decrypt_private_json,
    decrypt_private_text,
    encrypt_private_json,
    encrypt_private_text,
)


def test_private_text_and_json_are_encrypted_and_round_trip(monkeypatch):
    monkeypatch.setenv("ASTRA_ENVIRONMENT", "production")
    monkeypatch.setenv("ASTRA_DATA_ENCRYPTION_KEY", Fernet.generate_key().decode("ascii"))
    private_text = "A private astronomy conversation"
    private_json = [{"source": "NASA", "evidence": "Private research context"}]

    encrypted_text = encrypt_private_text(private_text)
    encrypted_json = encrypt_private_json(private_json)

    assert encrypted_text != private_text
    assert "Private research context" not in str(encrypted_json)
    assert decrypt_private_text(encrypted_text) == private_text
    assert decrypt_private_json(encrypted_json) == private_json


def test_production_fails_closed_without_encryption_key(monkeypatch):
    monkeypatch.setenv("ASTRA_ENVIRONMENT", "production")
    monkeypatch.delenv("ASTRA_DATA_ENCRYPTION_KEY", raising=False)
    with pytest.raises(RuntimeError, match="ASTRA_DATA_ENCRYPTION_KEY is required"):
        encrypt_private_text("must not be stored in plaintext")


def test_development_without_key_preserves_local_test_compatibility(monkeypatch):
    monkeypatch.setenv("ASTRA_ENVIRONMENT", "development")
    monkeypatch.delenv("ASTRA_DATA_ENCRYPTION_KEY", raising=False)
    value = "local development conversation"
    assert encrypt_private_text(value) == value
    assert decrypt_private_text(value) == value
