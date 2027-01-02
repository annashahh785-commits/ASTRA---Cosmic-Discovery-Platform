"""Validated payloads for account-owned ASTRA data."""

import json
from datetime import datetime
from typing import Any, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator, model_validator


class SavedDiscoveryCreate(BaseModel):
    source: Literal["NASA", "ESA"]
    source_url: str = Field(min_length=12, max_length=2048)
    title: str = Field(min_length=1, max_length=500)
    snapshot: dict[str, Any] | None = None

    @field_validator("source_url")
    @classmethod
    def validate_source_url(cls, value: str, info):
        parsed = urlparse(value)
        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("Discovery URL must use HTTPS.")
        host = parsed.hostname.lower()
        allowed = (
            ("nasa.gov", "apod.nasa.gov", "images-assets.nasa.gov")
            if info.data.get("source") == "NASA"
            else ("esa.int", "esahubble.org")
        )
        if not any(host == domain or host.endswith("." + domain) for domain in allowed):
            raise ValueError("Discovery URL does not match its declared source.")
        return value

    @field_validator("snapshot")
    @classmethod
    def limit_snapshot(cls, value):
        if value is not None and len(json.dumps(value, ensure_ascii=False)) > 20000:
            raise ValueError("Discovery snapshot is too large.")
        return value


class SavedEventCreate(BaseModel):
    source: Literal["astrovents"] = "astrovents"
    event_key: str = Field(min_length=1, max_length=255)
    event_name: str = Field(min_length=1, max_length=300)
    starts_at: datetime | None = None
    snapshot: dict[str, Any] | None = None

    @field_validator("snapshot")
    @classmethod
    def limit_snapshot(cls, value):
        if value is not None and len(json.dumps(value, ensure_ascii=False)) > 20000:
            raise ValueError("Event snapshot is too large.")
        return value

    @field_validator("event_key", "event_name")
    @classmethod
    def trim_event_text(cls, value):
        return value.strip()


class PreferencesUpdate(BaseModel):
    settings: dict[str, Any] = Field(default_factory=dict)

    @field_validator("settings")
    @classmethod
    def validate_settings(cls, value):
        allowed = {"interests", "language", "email_notifications", "discovery_source"}
        if set(value) - allowed:
            raise ValueError("Unsupported preference key.")
        if len(json.dumps(value, ensure_ascii=False)) > 10000:
            raise ValueError("Preferences are too large.")
        if "interests" in value:
            interests = value["interests"]
            if not isinstance(interests, list) or len(interests) > 30 or any(
                not isinstance(item, str) or not item.strip() or len(item.strip()) > 100
                for item in interests
            ):
                raise ValueError("Interests must be a list of up to 30 short strings.")
            value["interests"] = list(dict.fromkeys(item.strip().lower() for item in interests))
        if "language" in value and value["language"] not in {"en", "ur"}:
            raise ValueError("Language must be 'en' or 'ur'.")
        if "email_notifications" in value and not isinstance(value["email_notifications"], bool):
            raise ValueError("email_notifications must be a boolean.")
        if "discovery_source" in value and value["discovery_source"] not in {"all", "NASA", "ESA"}:
            raise ValueError("discovery_source must be all, NASA, or ESA.")
        return value


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=160)


class MessageCreate(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=20000)
    sources: list[Any] | None = None
    evidence: list[Any] | dict[str, Any] | None = None

    @model_validator(mode="after")
    def limit_metadata(self):
        metadata = {"sources": self.sources, "evidence": self.evidence}
        if len(json.dumps(metadata, ensure_ascii=False, default=str)) > 20000:
            raise ValueError("Message metadata is too large.")
        return self


class AccountDeletionRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128)
    confirmation: Literal["DELETE MY ACCOUNT"]


class ContentInteractionCreate(BaseModel):
    interaction_type: Literal["like", "bookmark", "view"]


class UserInterestsUpdate(BaseModel):
    interests: list[str] = Field(default_factory=list, max_length=30)

    @field_validator("interests")
    @classmethod
    def normalize_interests(cls, values):
        normalized = []
        seen = set()
        for value in values:
            item = value.strip().lower()
            if not item or len(item) > 100:
                raise ValueError("Each interest must contain 1 to 100 characters.")
            if item not in seen:
                normalized.append(item)
                seen.add(item)
        return normalized
