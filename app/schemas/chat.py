from uuid import UUID

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    conversation_id: UUID | None = None


class SourceSchema(BaseModel):
    organization: str | None = None
    title: str | None = None
    url: str | None = None


class EvidenceSchema(BaseModel):
    content: str
    source: str | None = None
    url: str | None = None


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceSchema]
    evidence: list[EvidenceSchema]
    conversation_id: UUID | None = None
