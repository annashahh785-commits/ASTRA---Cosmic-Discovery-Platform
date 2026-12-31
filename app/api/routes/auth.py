"""Cookie-based account authentication endpoints."""

import logging
import secrets
from datetime import datetime, timedelta, timezone
from html import escape

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import (
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    cookie_settings,
    get_current_user,
    require_csrf,
)
from app.auth.email import (
    email_delivery_configured,
    send_password_reset_email,
    send_verification_email,
)
from app.auth.security import hash_password, hash_token, new_token, verify_password
from app.database import get_db
from app.models.account import AuthToken, SecurityAuditEvent, User, UserProfile, UserSession
from app.schemas.auth import (
    LoginRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RegisterRequest,
    TokenRequest,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["authentication"])

SESSION_LIFETIME = timedelta(days=14)
VERIFICATION_LIFETIME = timedelta(hours=24)
RESET_LIFETIME = timedelta(minutes=30)
GENERIC_RESET_MESSAGE = "If an eligible account exists, password reset instructions will be sent."


def _send_verification_safely(recipient: str, token: str) -> None:
    try:
        send_verification_email(recipient, token)
    except Exception:
        logger.warning("ASTRA verification email delivery is unavailable.")


def _send_password_reset_safely(recipient: str, token: str) -> None:
    try:
        send_password_reset_email(recipient, token)
    except Exception:
        logger.warning("ASTRA password-reset email delivery is unavailable.")


def _record_security_event(db: Session, user_id, event_type: str) -> None:
    db.add(SecurityAuditEvent(user_id=user_id, event_type=event_type, metadata_json={}))


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _issue_auth_token(db: Session, user: User, purpose: str, lifetime: timedelta) -> str:
    now = _utcnow()
    db.execute(
        update(AuthToken)
        .where(
            AuthToken.user_id == user.id,
            AuthToken.purpose == purpose,
            AuthToken.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )
    raw_token = new_token()
    db.add(AuthToken(
        user_id=user.id,
        purpose=purpose,
        token_hash=hash_token(raw_token),
        expires_at=now + lifetime,
    ))
    return raw_token


def _consume_auth_token(db: Session, raw_token: str, purpose: str, now: datetime):
    token_record = db.scalar(select(AuthToken).where(
        AuthToken.token_hash == hash_token(raw_token),
        AuthToken.purpose == purpose,
        AuthToken.consumed_at.is_(None),
        AuthToken.expires_at > now,
    ))
    if token_record is None:
        return None
    consumed_id = db.execute(
        update(AuthToken)
        .where(
            AuthToken.id == token_record.id,
            AuthToken.consumed_at.is_(None),
            AuthToken.expires_at > now,
        )
        .values(consumed_at=now)
        .returning(AuthToken.id)
        .execution_options(synchronize_session=False)
    ).scalar_one_or_none()
    if consumed_id is None:
        return None
    token_record.consumed_at = now
    return token_record


def _set_session_cookie(response: Response, raw_token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        **cookie_settings(),
    )


def _clear_auth_cookies(response: Response) -> None:
    settings = cookie_settings()
    response.delete_cookie(SESSION_COOKIE_NAME, path=settings["path"], domain=settings.get("domain"), secure=settings["secure"], httponly=True, samesite=settings["samesite"])
    response.delete_cookie(CSRF_COOKIE_NAME, path=settings["path"], domain=settings.get("domain"), secure=settings["secure"], httponly=False, samesite=settings["samesite"])


def _public_user(user: User, db: Session) -> dict:
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    return {
        "id": str(user.id),
        "email": user.email,
        "display_name": profile.display_name if profile else None,
        "email_verified": user.email_verified_at is not None,
        "created_at": user.created_at.isoformat(),
    }


@router.get("/csrf")
def issue_csrf_token(response: Response):
    """Issue a readable double-submit CSRF cookie for browser clients."""
    token = secrets.token_urlsafe(32)
    settings = cookie_settings()
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=token,
        max_age=60 * 60 * 12,
        secure=settings["secure"],
        httponly=False,
        samesite=settings["samesite"],
        path="/",
        domain=settings.get("domain"),
    )
    return {"csrf_token": token}


@router.post("/register", status_code=status.HTTP_202_ACCEPTED)
def register(payload: RegisterRequest, request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    require_csrf(request)
    if not email_delivery_configured():
        raise HTTPException(status_code=503, detail="Account email is not configured yet.")
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        if existing.account_status == "pending_verification" and verify_password(payload.password, existing.password_hash):
            raw_token = _issue_auth_token(db, existing, "email_verification", VERIFICATION_LIFETIME)
            db.commit()
            background_tasks.add_task(_send_verification_safely, existing.email, raw_token)
        return {"message": "If registration can proceed, verification instructions will be sent."}

    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        account_status="pending_verification",
    )
    db.add(user)
    db.flush()
    db.add(UserProfile(user_id=user.id, display_name=payload.display_name))
    _record_security_event(db, user.id, "account_registered")
    raw_token = _issue_auth_token(db, user, "email_verification", VERIFICATION_LIFETIME)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return {"message": "If registration can proceed, verification instructions will be sent."}
    background_tasks.add_task(_send_verification_safely, user.email, raw_token)
    return {"message": "If registration can proceed, verification instructions will be sent."}


@router.get("/verify-email", response_class=HTMLResponse)
def verification_form(token: str):
    """Render a confirmation page; GET never consumes the one-time token."""
    safe_token = escape(token, quote=True)
    return HTMLResponse(
        "<!doctype html><html><head><meta charset='utf-8'><title>Verify ASTRA email</title>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'></head>"
        "<body><main><h1>Verify your ASTRA email</h1>"
        "<p>Press the button below to activate your account.</p>"
        f"<button id='verify' data-token='{safe_token}' type='button'>Verify email</button>"
        "<p id='result' role='status'></p>"
        "<script>const button=document.getElementById('verify');button.addEventListener('click',async()=>{"
        "const r=await fetch('/auth/verify-email',{method:'POST',headers:{'Content-Type':'application/json'},"
        "body:JSON.stringify({token:button.dataset.token})});"
        "document.getElementById('result').textContent=r.ok?'Email verified. You can now sign in.':'This link is invalid or has expired.';"
        "});</script></main></body></html>",
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
    )


@router.post("/verify-email")
def verify_email(payload: TokenRequest, db: Session = Depends(get_db)):
    now = _utcnow()
    token_record = _consume_auth_token(db, payload.token, "email_verification", now)
    if token_record is None:
        raise HTTPException(status_code=400, detail="This verification link is invalid or has expired.")
    user = db.get(User, token_record.user_id)
    if user is None or user.account_status != "pending_verification":
        raise HTTPException(status_code=400, detail="This verification link is invalid or has expired.")
    token_record.consumed_at = now
    user.email_verified_at = now
    user.account_status = "active"
    _record_security_event(db, user.id, "email_verified")
    db.commit()
    return {"message": "Email verified. You can now sign in to ASTRA."}


@router.post("/login")
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    require_csrf(request)
    user = db.scalar(select(User).where(User.email == payload.email))
    # Run a password verification even for unknown addresses to reduce timing differences.
    if user is None:
        hash_password(payload.password)
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    if user.account_status != "active" or user.email_verified_at is None:
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")

    raw_token = new_token()
    session_record = UserSession(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=_utcnow() + SESSION_LIFETIME,
    )
    db.add(session_record)
    _record_security_event(db, user.id, "login_succeeded")
    db.commit()
    _set_session_cookie(response, raw_token)
    return {"user": _public_user(user, db)}


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    require_csrf(request)
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    if raw_token:
        session_record = db.scalar(select(UserSession).where(
            UserSession.token_hash == hash_token(raw_token),
            UserSession.revoked_at.is_(None),
        ))
        if session_record:
            session_record.revoked_at = _utcnow()
            _record_security_event(db, session_record.user_id, "logout")
            db.commit()
    _clear_auth_cookies(response)
    return {"message": "Signed out."}


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"user": _public_user(user, db)}


@router.get("/password-reset", response_class=HTMLResponse)
def password_reset_form(token: str):
    """Render the reset form; the token is consumed only on explicit submission."""
    safe_token = escape(token, quote=True)
    return HTMLResponse(
        "<!doctype html><html><head><meta charset='utf-8'><title>Reset ASTRA password</title>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'></head>"
        "<body><main><h1>Choose a new password</h1>"
        "<p>Use at least 12 characters. Your other active sessions will be signed out.</p>"
        f"<input id='reset-token' type='hidden' value='{safe_token}'>"
        "<form id='reset-form'><label>New password <input id='new-password' type='password' minlength='12' maxlength='128' required autocomplete='new-password'></label>"
        "<button type='submit'>Update password</button></form><p id='result' role='status'></p>"
        "<script>document.getElementById('reset-form').addEventListener('submit',async(e)=>{e.preventDefault();"
        "const r=await fetch('/auth/password-reset/confirm',{method:'POST',headers:{'Content-Type':'application/json'},"
        "body:JSON.stringify({token:document.getElementById('reset-token').value,new_password:document.getElementById('new-password').value})});"
        "document.getElementById('result').textContent=r.ok?'Password updated. You can now sign in.':'This link is invalid or expired, or the password did not meet the requirements.';"
        "});</script></main></body></html>",
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
    )


@router.post("/password-reset/request", status_code=status.HTTP_202_ACCEPTED)
def request_password_reset(payload: PasswordResetRequest, request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    require_csrf(request)
    user = db.scalar(select(User).where(User.email == payload.email))
    if email_delivery_configured() and user is not None and user.account_status == "active" and user.email_verified_at is not None:
        raw_token = _issue_auth_token(db, user, "password_reset", RESET_LIFETIME)
        db.commit()
        background_tasks.add_task(_send_password_reset_safely, user.email, raw_token)
    return {"message": GENERIC_RESET_MESSAGE}


@router.post("/password-reset/confirm")
def confirm_password_reset(payload: PasswordResetConfirmRequest, response: Response, db: Session = Depends(get_db)):
    now = _utcnow()
    token_record = _consume_auth_token(db, payload.token, "password_reset", now)
    if token_record is None:
        raise HTTPException(status_code=400, detail="This password reset link is invalid or has expired.")
    user = db.get(User, token_record.user_id)
    if user is None or user.account_status != "active":
        raise HTTPException(status_code=400, detail="This password reset link is invalid or has expired.")
    token_record.consumed_at = now
    user.password_hash = hash_password(payload.new_password)
    _record_security_event(db, user.id, "password_reset_completed")
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()
    _clear_auth_cookies(response)
    return {"message": "Password updated. Please sign in again."}
