import logging

from fastapi import APIRouter, HTTPException
from app.schemas.chat import ChatRequest, ChatResponse

from app.modules.mystery.service import (
    investigate,
    InvestigationServiceError,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    try:
        result = investigate(
            request.question,
            conversation_history=[
                message.model_dump() for message in request.conversation_history
            ],
        )
        return ChatResponse(**result)
    except InvestigationServiceError as exc:
        # Keep provider, filesystem, and configuration details in server-side
        # diagnostics only. Public responses must never expose exception text.
        logger.error(
            "ASTRA investigation failed (%s)",
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=503,
            detail="The AI investigation service is temporarily unavailable. Please try again shortly.",
        ) from exc
