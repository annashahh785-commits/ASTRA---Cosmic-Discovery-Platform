"""ORM model package.

Import model modules here so Alembic can discover them through Base.metadata.
"""

from app.models.account import (
    AuthToken,
    ConsentRecord,
    Conversation,
    Message,
    PrivacyRequest,
    SavedDiscovery,
    SavedEvent,
    SecurityAuditEvent,
    User,
    UserPreference,
    UserProfile,
    UserSession,
)
from app.models.platform import (
    AstronomyEvent,
    AstronomyObservation,
    BackgroundJob,
    ContentInteraction,
    ContentItem,
    ContentSource,
    DataSyncRun,
    UserInterest,
    UserNotification,
    KnowledgeDocument,
    KnowledgeChunk,
)

__all__ = [
    "AuthToken",
    "ConsentRecord",
    "Conversation",
    "Message",
    "PrivacyRequest",
    "SavedDiscovery",
    "SavedEvent",
    "SecurityAuditEvent",
    "User",
    "UserPreference",
    "UserProfile",
    "UserSession",
    "AstronomyEvent",
    "AstronomyObservation",
    "BackgroundJob",
    "ContentInteraction",
    "ContentItem",
    "ContentSource",
    "DataSyncRun",
    "UserInterest",
    "UserNotification",
    "KnowledgeDocument",
    "KnowledgeChunk",
]
