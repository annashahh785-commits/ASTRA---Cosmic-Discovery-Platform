"""Request authentication and CSRF protections."""

import hmac
import os
from urllib.parse import urlsplit
from datetime import datetime, timezone

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.account import User, UserSession
from app.auth.security import hash_token

SESSION_COOKIE_NAME = "astra_session"
CSRF_COOKIE_NAME = "astra_csrf"
CSRF_HEADER_NAME = "x-csrf-token"


def _validated_origin(value: str) -> str | None:
    origin = value.strip().rstrip("/")
    if not origin or origin == "*":
        return None
    try:
        parsed = urlsplit(origin)
        if (
            parsed.username
            or parsed.password
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
            or not parsed.hostname
        ):
            return None
        if parsed.scheme == "https":
            return f"https://{parsed.netloc}".lower()
        if parsed.scheme == "http" and parsed.hostname.lower() in {"localhost", "127.0.0.1"}:
            return f"http://{parsed.netloc}".lower()
    except ValueError:
        return None
    return None


def allowed_origins() -> set[str]:
    configured = os.getenv("ASTRA_ALLOWED_ORIGINS", "")
    origins = {
        validated
        for item in configured.split(",")
        if (validated := _validated_origin(item)) is not None
    }
    vercel_url = os.getenv("VERCEL_URL", "").strip()
    if vercel_url:
        preview_origin = _validated_origin(f"https://{vercel_url}")
        if preview_origin:
            origins.add(preview_origin)
    if os.getenv("ASTRA_ENVIRONMENT", "production" if os.getenv("VERCEL") else "development").lower() != "production":
        origins.update({
            "http://localhost:5501",
            "http://127.0.0.1:5501",
            "http://localhost:8765",
            "http://127.0.0.1:8765",
        })
    return origins


def require_allowed_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if not origin or origin.rstrip("/") not in allowed_origins():
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Request origin is not allowed.")


def require_csrf(request: Request) -> None:
    require_allowed_origin(request)
    cookie_token = request.cookies.get(CSRF_COOKIE_NAME, "")
    header_token = request.headers.get(CSRF_HEADER_NAME, "")
    if not cookie_token or not header_token or not hmac.compare_digest(cookie_token, header_token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF validation failed.")


def cookie_settings() -> dict:
    same_site = os.getenv("SESSION_COOKIE_SAMESITE", "lax").lower()
    if same_site not in {"lax", "strict", "none"}:
        same_site = "lax"
    secure = os.getenv("SESSION_COOKIE_SECURE", "true").lower() == "true"
    if same_site == "none" or os.getenv("ASTRA_ENVIRONMENT", "production" if os.getenv("VERCEL") else "development").lower() == "production":
        secure = True
    settings = {
        "secure": secure,
        "httponly": True,
        "samesite": same_site,
        "path": "/",
    }
    domain = os.getenv("SESSION_COOKIE_DOMAIN")
    if domain:
        settings["domain"] = domain
    return settings


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    if not raw_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    session_record = db.scalar(
        select(UserSession).where(
            UserSession.token_hash == hash_token(raw_token),
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > datetime.now(timezone.utc),
        )
    )
    if session_record is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    user = db.get(User, session_record.user_id)
    if user is None or user.account_status != "active" or user.email_verified_at is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    return user


def get_optional_db(request: Request):
    """Open a DB session only when a session cookie is presented.

    This preserves anonymous public chat when DATABASE_URL is not configured.
    """
    if not request.cookies.get(SESSION_COOKIE_NAME):
        yield None
        return
    try:
        yield from get_db()
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        ) from exc


def get_optional_current_user(
    request: Request,
    db: Session | None = Depends(get_optional_db),
) -> User | None:
    """Return None only when no session cookie is present."""
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    if not raw_token:
        return None
    if db is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    session_record = db.scalar(
        select(UserSession).where(
            UserSession.token_hash == hash_token(raw_token),
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > datetime.now(timezone.utc),
        )
    )
    if session_record is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    user = db.get(User, session_record.user_id)
    if user is None or user.account_status != "active" or user.email_verified_at is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    return user
