"""Small transactional service for durable in-app notifications."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.models.platform import UserNotification


def create_notification(
    db: Session,
    user_id: UUID,
    notification_type: str,
    title: str,
    body: str | None = None,
    payload: dict | None = None,
) -> UserNotification:
    """Add a bounded, owner-scoped notification to the current transaction.

    The caller owns commit/rollback so the notification can be committed atomically
    with the account action that caused it.
    """
    notification = UserNotification(
        user_id=user_id,
        notification_type=notification_type[:64],
        title=title[:200],
        body=body[:2000] if body else None,
        payload=payload or {},
    )
    db.add(notification)
    return notification
