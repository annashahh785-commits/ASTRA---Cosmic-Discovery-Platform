"""Request authentication and CSRF protections."""

import hmac
import os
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


def allowed_origins() -> set[str]:
    configured = os.getenv("ASTRA_ALLOWED_ORIGINS", "")
    origins = {item.strip().rstrip("/") for item in configured.split(",") if item.strip()}
    if os.getenv("ASTRA_ENVIRONMENT", "development").lower() != "production":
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
    if same_site == "none":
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

    if db is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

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


def get_optional_db(request: Request):
    """Open a DB session only when a session cookie is presented.

    This preserves anonymous public chat when DATABASE_URL is not configured.
    """
    if not request.cookies.get(SESSION_COOKIE_NAME):
        yield None
        return
    yield from get_db()


def get_optional_current_user(
    request: Request,
    db: Session | None = Depends(get_optional_db),
) -> User | None:
    """Return the signed-in user, or None for a genuinely anonymous request.

    A missing session cookie is anonymous access. A present but invalid,
    expired, revoked, or ineligible session is rejected rather than silently
    downgraded to anonymous access.
    """
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    if not raw_token:
        return None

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

