import logging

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
    """Return a stable public diagnostic without exposing provider internals."""
    return "The upstream AI service could not complete the request."

@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    try:
        result = investigate(request.question)
        return ChatResponse(**result)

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
