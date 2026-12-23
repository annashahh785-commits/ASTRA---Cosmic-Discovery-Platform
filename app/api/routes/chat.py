import logging
import os

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from app.schemas.chat import ChatRequest, ChatResponse

from app.modules.mystery.service import (
    investigate,
    InvestigationServiceError
)

logger = logging.getLogger(__name__)

router = APIRouter()


def _safe_error_detail(exc: Exception) -> str:
    """Expose a redacted diagnostic to Swagger without exposing credentials."""
    cause = exc.__cause__ or exc
    message = str(cause)
    for env_name in ("HUGGINGFACEHUB_API_TOKEN", "HF_TOKEN"):
        secret = os.getenv(env_name)
        if secret:
            message = message.replace(secret, "[REDACTED]")
    return f"{type(cause).__name__}: {message[:500]}"


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    try:
        result = investigate(request.question)
        return ChatResponse(**result)

    except InvestigationServiceError as exc:
        logger.exception("ASTRA investigation failed")

        # Temporary actionable diagnostic: the public error no longer hides
        # the underlying provider/runtime failure behind a generic 503.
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
