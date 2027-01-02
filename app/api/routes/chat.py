import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.auth.dependencies import SESSION_COOKIE_NAME, allowed_origins, get_optional_current_user, get_optional_db, require_csrf
from app.models.account import Conversation, Message, User, UserSession
from app.security_data_protection import encrypt_private_json, encrypt_private_text
from app.auth.security import hash_token
from app.database.session import get_session_factory
from app.schemas.chat import ChatRequest, ChatResponse

from app.modules.mystery.service import (
    investigate,
    InvestigationServiceError
)

logger = logging.getLogger(__name__)

router = APIRouter()


MAX_WEBSOCKET_MESSAGE_BYTES = 64 * 1024
MAX_WEBSOCKET_MESSAGES_PER_CONNECTION = 30


def _persist_chat_turn(
    db: Session,
    user: User,
    request: ChatRequest,
    response: ChatResponse,
) -> str:
    """Persist one successful user/assistant turn in an owned conversation."""
    conversation = None
    if request.conversation_id is not None:
        conversation = db.scalar(
            select(Conversation).where(
                Conversation.id == request.conversation_id,
                Conversation.user_id == user.id,
            )
        )
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")
    else:
        title = request.question.strip()
        conversation = Conversation(
            user_id=user.id,
            title=encrypt_private_text(title[:157] + ("..." if len(title) > 160 else "")),
        )
        db.add(conversation)
        db.flush()

    turn_time = datetime.now(timezone.utc)
    db.add_all([
        Message(
            conversation_id=conversation.id,
            role="user",
            content=encrypt_private_text(request.question),
            created_at=turn_time,
        ),
        Message(
            conversation_id=conversation.id,
            role="assistant",
            content=encrypt_private_text(response.answer),
            sources=encrypt_private_json([item.model_dump(mode="json") for item in response.sources]),
            evidence=encrypt_private_json([item.model_dump(mode="json") for item in response.evidence]),
            created_at=turn_time + timedelta(microseconds=1),
        ),
    ])
    conversation.updated_at = datetime.now(timezone.utc)
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.error("ASTRA chat persistence failed; error_type=%s", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="Your response was generated, but ASTRA could not save this conversation. Please try again.",
        )
    return str(conversation.id)


def _conversation_belongs_to_user(user_id: UUID, conversation_id: UUID) -> bool:
    """Check ownership with a short-lived database session."""
    db = get_session_factory()()
    try:
        return db.scalar(
            select(Conversation.id).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
            )
        ) is not None
    finally:
        db.close()


def _persist_websocket_turn(
    user_id: UUID,
    token_hash: str,
    request: ChatRequest,
    response: ChatResponse,
) -> str:
    """Re-load the account and persist a WebSocket turn in a short transaction."""
    db = get_session_factory()()
    try:
        active_session = db.scalar(select(UserSession.id).where(
            UserSession.user_id == user_id,
            UserSession.token_hash == token_hash,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > datetime.now(timezone.utc),
        ))
        user = db.get(User, user_id)
        if active_session is None or user is None or user.account_status != "active" or user.email_verified_at is None:
            raise HTTPException(status_code=401, detail="Authentication required.")
        return _persist_chat_turn(db, user, request, response)
    finally:
        db.close()


def _websocket_session_is_active(user_id: UUID, token_hash: str) -> bool:
    """Revalidate an authenticated socket's session before every new turn."""
    db = get_session_factory()()
    try:
        session_record = db.scalar(
            select(UserSession).where(
                UserSession.user_id == user_id,
                UserSession.token_hash == token_hash,
                UserSession.revoked_at.is_(None),
                UserSession.expires_at > datetime.now(timezone.utc),
            )
        )
        if session_record is None:
            return False
        user = db.get(User, user_id)
        return bool(user and user.account_status == "active" and user.email_verified_at is not None)
    finally:
        db.close()


@router.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    http_request: Request,
    user: User | None = Depends(get_optional_current_user),
    db: Session | None = Depends(get_optional_db),
):
    # Anonymous public chat remains available. Cookie-authenticated chat is
    # state-changing because it creates or updates private account data.
    if user is not None:
        require_csrf(http_request)
    elif payload.conversation_id is not None:
        raise HTTPException(status_code=401, detail="Authentication required.")

    if user is not None and db is None:
        raise HTTPException(status_code=503, detail="Account storage is temporarily unavailable.")

    if user is not None and payload.conversation_id is not None:
        owned = db.scalar(
            select(Conversation.id).where(
                Conversation.id == payload.conversation_id,
                Conversation.user_id == user.id,
            )
        )
        if owned is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")

    try:
        result = investigate(payload.question)
        response = ChatResponse(**result)
        if user is not None:
            if db is None:
                raise HTTPException(status_code=503, detail="Account storage is temporarily unavailable.")
            response.conversation_id = UUID(_persist_chat_turn(db, user, payload, response))
        return response

    except InvestigationServiceError as exc:
        logger.error(
            "ASTRA investigation failed; error_type=%s",
            type(exc.__cause__ or exc).__name__,
        )
        raise HTTPException(
            status_code=503,
            detail="The AI investigation service is temporarily unavailable.",
        ) from exc


@router.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    """Bounded WebSocket chat with short-lived authenticated DB sessions."""
    raw_token = websocket.cookies.get(SESSION_COOKIE_NAME)
    user_id = None
    session_token_hash = hash_token(raw_token) if raw_token else None

    if raw_token:
        origin = websocket.headers.get("origin", "").rstrip("/")
        if not origin or origin not in allowed_origins():
            await websocket.close(code=4403, reason="WebSocket origin is not allowed.")
            return
        db = None
        try:
            db = get_session_factory()()
            session_record = db.scalar(
                select(UserSession).where(
                    UserSession.token_hash == hash_token(raw_token),
                    UserSession.revoked_at.is_(None),
                    UserSession.expires_at > datetime.now(timezone.utc),
                )
            )
            if session_record is None:
                await websocket.close(code=4401, reason="Authentication required.")
                return
            user = db.get(User, session_record.user_id)
            if user is None or user.account_status != "active" or user.email_verified_at is None:
                await websocket.close(code=4401, reason="Authentication required.")
                return
            user_id = user.id
        except Exception as exc:
            logger.error("ASTRA WebSocket authentication unavailable; error_type=%s", type(exc).__name__)
            await websocket.close(code=1013, reason="Account storage is temporarily unavailable.")
            return
        finally:
            if db is not None:
                db.close()

    await websocket.accept()
    messages_received = 0
    try:
        while True:
            request_id = None
            try:
                raw_payload = await websocket.receive_text()
                if len(raw_payload.encode("utf-8")) > MAX_WEBSOCKET_MESSAGE_BYTES:
                    await websocket.close(code=1009, reason="Message is too large.")
                    return
                messages_received += 1
                if messages_received > MAX_WEBSOCKET_MESSAGES_PER_CONNECTION:
                    await websocket.close(code=1008, reason="Connection message limit reached.")
                    return
                envelope = json.loads(raw_payload)
                if isinstance(envelope, dict):
                    candidate_id = envelope.get("request_id")
                    request_id = candidate_id if isinstance(candidate_id, str) and len(candidate_id) <= 80 else None
                    payload = envelope.get("data", envelope)
                else:
                    payload = envelope
                request = ChatRequest.model_validate(payload)
            except (ValueError, ValidationError):
                await websocket.send_json({
                    "type": "error",
                    "request_id": request_id,
                    "message": "Send a JSON object with a question containing 3 to 1000 characters.",
                })
                continue

            if request.conversation_id is not None and user_id is None:
                await websocket.send_json({
                    "type": "error",
                    "request_id": request_id,
                    "message": "Authentication required to continue a saved conversation.",
                })
                continue
            if request.conversation_id is not None and user_id is not None:
                try:
                    owned = await run_in_threadpool(
                        _conversation_belongs_to_user, user_id, request.conversation_id
                    )
                except Exception as exc:
                    logger.error("ASTRA WebSocket ownership check failed; error_type=%s", type(exc).__name__)
                    await websocket.send_json({
                        "type": "error",
                        "request_id": request_id,
                        "message": "Account storage is temporarily unavailable. Please retry.",
                    })
                    continue
                if not owned:
                    await websocket.send_json({
                        "type": "error",
                        "request_id": request_id,
                        "message": "Conversation not found.",
                    })
                    continue

            if user_id is not None:
                try:
                    active = await run_in_threadpool(_websocket_session_is_active, user_id, session_token_hash)
                except Exception as exc:
                    logger.error("ASTRA WebSocket session revalidation failed; error_type=%s", type(exc).__name__)
                    await websocket.close(code=1013, reason="Account storage is temporarily unavailable.")
                    return
                if not active:
                    await websocket.close(code=4401, reason="Authentication required.")
                    return

            try:
                result = await asyncio.wait_for(
                    run_in_threadpool(investigate, request.question), timeout=90
                )
                response = ChatResponse(**result)
                if user_id is not None:
                    response.conversation_id = UUID(await run_in_threadpool(
                        _persist_websocket_turn, user_id, session_token_hash, request, response
                    ))
                await websocket.send_json({
                    "type": "response",
                    "request_id": request_id,
                    "data": response.model_dump(mode="json"),
                })
            except (InvestigationServiceError, HTTPException) as exc:
                logger.error(
                    "ASTRA WebSocket request failed; error_type=%s",
                    type(exc.__cause__ or exc).__name__,
                )
                await websocket.send_json({
                    "type": "error",
                    "request_id": request_id,
                    "message": "ASTRA could not complete or save that request. Please try again.",
                })
            except Exception as exc:
                logger.error(
                    "Unexpected ASTRA WebSocket response error; error_type=%s",
                    type(exc).__name__,
                )
                await websocket.send_json({
                    "type": "error",
                    "request_id": request_id,
                    "message": "ASTRA could not process that message. Please try again.",
                })

    except WebSocketDisconnect:
        logger.info("ASTRA WebSocket disconnected")
