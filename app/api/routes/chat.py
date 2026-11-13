import logging

from fastapi import APIRouter, HTTPException
from app.schemas.chat import ChatRequest, ChatResponse

from app.modules.mystery.service import (
    investigate,
    InvestigationServiceError
)

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    try:
        result = investigate(request.question)
        return ChatResponse(**result)

    except InvestigationServiceError as exc:
        logger.exception("ASTRA investigation failed")

        raise HTTPException(
            status_code=503,
            detail="The AI investigation service is temporarily unavailable."
        ) from exc