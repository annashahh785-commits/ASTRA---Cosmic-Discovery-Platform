import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.auth.dependencies import SESSION_COOKIE_NAME, allowed_origins, get_optional_current_user, get_optional_db, require_csrf
from app.models.account import Conversation, Message, User
from app.schemas.chat import ChatRequest, ChatResponse

from app.modules.mystery.service import (
    investigate,
    InvestigationServiceError
)

logger = logging.getLogger(__name__)

router = APIRouter()


def _safe_error_detail(exc: Exception) -> str:
    """Return a stable public diagnostic without exposing provider internals."""
    return "The upstream AI service could not complete the request."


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
            title=title[:157] + ("..." if len(title) > 160 else ""),
        )
        db.add(conversation)
        db.flush()

    turn_time = datetime.now(timezone.utc)
    db.add_all([
        Message(
            conversation_id=conversation.id,
            role="user",
            content=request.question,
            created_at=turn_time,
        ),
        Message(
            conversation_id=conversation.id,
            role="assistant",
            content=response.answer,
            sources=[item.model_dump(mode="json") for item in response.sources],
            evidence=[item.model_dump(mode="json") for item in response.evidence],
            created_at=turn_time + timedelta(microseconds=1),
        ),
    ])
    conversation.updated_at = datetime.now(timezone.utc)
    try:
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("ASTRA chat persistence failed")
        raise HTTPException(
            status_code=503,
            detail="Your response was generated, but ASTRA could not save this conversation. Please try again.",
        )
    return str(conversation.id)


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
        logger.exception("ASTRA investigation failed")

        # Keep provider details in server logs only; never return credentials or
        # internal request diagnostics to browser clients.
        raise HTTPException(
            status_code=503,
            detail={
                "message": "The AI investigation service is temporarily unavailable.",
                "diagnostic": _safe_error_detail(exc),
            },
        ) from exc


@router.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    """Keep a chat connection open and handle multiple questions per session."""
    # Browsers attach cookies to WebSocket handshakes automatically. If a
    # session cookie is present, require the exact configured frontend origin
    # to prevent cross-site WebSocket hijacking.
    if websocket.cookies.get(SESSION_COOKIE_NAME):
        origin = websocket.headers.get("origin", "").rstrip("/")
        if not origin or origin not in allowed_origins():
            await websocket.close(code=4403, reason="WebSocket origin is not allowed.")
            return
    await websocket.accept()

    try:
        while True:
            try:
                payload = await websocket.receive_json()
                request = ChatRequest.model_validate(payload)
            except (ValueError, ValidationError):
                await websocket.send_json({
                    "type": "error",
                    "message": "Send a JSON object with a question containing 3 to 1000 characters.",
                })
                continue

            try:
                # investigate() is synchronous and may perform network/model I/O.
                # Run it in a worker thread so this WebSocket can keep receiving
                # and sending without blocking the ASGI event loop.
                result = await run_in_threadpool(investigate, request.question)
                response = ChatResponse(**result)
                await websocket.send_json({
                    "type": "response",
                    "data": response.model_dump(mode="json"),
                })
            except InvestigationServiceError as exc:
                logger.exception("ASTRA WebSocket investigation failed")
                await websocket.send_json({
                    "type": "error",
                    "message": "The AI investigation service is temporarily unavailable.",
                    "diagnostic": _safe_error_detail(exc),
                })
            except Exception:
                logger.exception("Unexpected ASTRA WebSocket response error")
                await websocket.send_json({
                    "type": "error",
                    "message": "ASTRA could not process that message. Please try again.",
                })

    except WebSocketDisconnect:
        logger.info("ASTRA chat WebSocket disconnected")
