"""Application-layer encryption for private conversation data.

The encryption key is supplied out-of-band through ASTRA_DATA_ENCRYPTION_KEY.
Never log, commit, or return this key. Production writes fail closed without it.
"""
import json
import os
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

TEXT_PREFIX = "enc:v1:"
JSON_MARKER = "_astra_encrypted_v1"


@lru_cache(maxsize=1)
def _fernet() -> Fernet | None:
    raw_key = os.getenv("ASTRA_DATA_ENCRYPTION_KEY")
    if not raw_key:
        if os.getenv("ASTRA_ENVIRONMENT", "development").lower() == "production":
            raise RuntimeError("ASTRA_DATA_ENCRYPTION_KEY is required in production.")
        return None
    try:
        return Fernet(raw_key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise RuntimeError("ASTRA_DATA_ENCRYPTION_KEY is invalid.") from exc


def encrypt_private_text(value: str | None) -> str | None:
    if value is None:
        return None
    cipher = _fernet()
    if cipher is None:
        return value
    if value.startswith(TEXT_PREFIX):
        return value
    return TEXT_PREFIX + cipher.encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_private_text(value: str | None) -> str | None:
    if value is None or not value.startswith(TEXT_PREFIX):
        return value
    cipher = _fernet()
    if cipher is None:
        raise RuntimeError("An encryption key is required to read protected ASTRA data.")
    try:
        return cipher.decrypt(value[len(TEXT_PREFIX):].encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeEncodeError) as exc:
        raise RuntimeError("Protected ASTRA data could not be decrypted.") from exc


def encrypt_private_json(value):
    if value is None:
        return None
    cipher = _fernet()
    if cipher is None:
        return value
    serialized = json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)
    return {JSON_MARKER: cipher.encrypt(serialized.encode("utf-8")).decode("ascii")}


def decrypt_private_json(value):
    if not isinstance(value, dict) or JSON_MARKER not in value:
        return value
    cipher = _fernet()
    if cipher is None:
        raise RuntimeError("An encryption key is required to read protected ASTRA data.")
    try:
        raw = cipher.decrypt(value[JSON_MARKER].encode("ascii"))
        return json.loads(raw.decode("utf-8"))
    except (InvalidToken, UnicodeEncodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("Protected ASTRA data could not be decrypted.") from exc
