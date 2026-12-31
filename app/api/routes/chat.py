import logging
import uuid

from fastapi import APIRouter, HTTPException, Request
from app.schemas.chat import ChatRequest, ChatResponse

from app.modules.mystery.service import (
    investigate,
    InvestigationServiceError,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, http_request: Request):
    request_id = http_request.headers.get("x-request-id") or str(uuid.uuid4())
    try:
        result = investigate(request.question)
        return ChatResponse(**result)
    except InvestigationServiceError as exc:
        # Never return provider exception text, stack traces, or credentials.
        # Keep only a non-sensitive exception class and correlation ID in logs.
        logger.error(
            "ASTRA investigation failed; request_id=%s error_type=%s",
            request_id,
            type(exc.__cause__ or exc).__name__,
        )
        raise HTTPException(
            status_code=503,
            detail={
                "message": "The AI investigation service is temporarily unavailable.",
                "request_id": request_id,
            },
        ) from exc
