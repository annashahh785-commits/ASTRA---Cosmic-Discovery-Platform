from typing import Literal

from pydantic import BaseModel, Field


class ConversationMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    # Greetings such as "hi" are valid conversational messages.
    question: str = Field(min_length=1, max_length=1000)
    conversation_history: list[ConversationMessage] = Field(default_factory=list, max_length=12)


class SourceSchema(BaseModel):
    organization: str | None = None
    title: str | None = None
    url: str | None = None


class EvidenceSchema(BaseModel):
    content: str
    source: str | None = None
    organization: str | None = None
    published: str | None = None
    url: str | None = None


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceSchema]
    evidence: list[EvidenceSchema]
