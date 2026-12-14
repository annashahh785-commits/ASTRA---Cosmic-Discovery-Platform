import logging
import os

from fastapi import APIRouter, HTTPException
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
        result = investigate(\n            request.question,\n            conversation_history=[message.model_dump() for message in request.conversation_history],\n        )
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
