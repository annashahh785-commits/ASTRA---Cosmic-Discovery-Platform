"""Authenticated CRUD endpoints for user-owned ASTRA data."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import CSRF_COOKIE_NAME, SESSION_COOKIE_NAME, cookie_settings, get_current_user, require_csrf
from app.database import get_db
from app.security_data_protection import (
    decrypt_private_json, decrypt_private_text,
    encrypt_private_json, encrypt_private_text,
)
from app.models.platform import ContentInteraction, ContentItem, UserInterest, UserNotification
from app.models.account import (
    AuthToken,
    ConsentRecord,
    Conversation,
    Message,
    PrivacyRequest,
    SecurityAuditEvent,
    SavedDiscovery,
    SavedEvent,
    User,
    UserProfile,
    UserSession,
    UserPreference,
)
from app.modules.notifications.service import create_notification
from app.schemas.account_data import (
    ConversationCreate,
    MessageCreate,
    PreferencesUpdate,
    SavedDiscoveryCreate,
    SavedEventCreate,
    AccountDeletionRequest,
    ContentInteractionCreate,
    UserInterestsUpdate,
)

router = APIRouter(prefix="/account", tags=["account data"])


def _owned_or_404(db: Session, model, record_id: uuid.UUID, user_id: uuid.UUID):
    record = db.scalar(select(model).where(model.id == record_id, model.user_id == user_id))
    if record is None:
        raise HTTPException(status_code=404, detail="Resource not found.")
    return record


def _discovery_dict(item: SavedDiscovery) -> dict:
    return {
        "id": str(item.id), "source": item.source, "source_url": item.source_url,
        "title": decrypt_private_text(item.title), "snapshot": item.snapshot, "saved_at": item.saved_at.isoformat(),
    }


def _event_dict(item: SavedEvent) -> dict:
    return {
        "id": str(item.id), "source": item.source, "event_key": item.event_key,
        "event_name": item.event_name,
        "starts_at": item.starts_at.isoformat() if item.starts_at else None,
        "snapshot": item.snapshot, "saved_at": item.saved_at.isoformat(),
    }


def _message_dict(item: Message) -> dict:
    return {
        "id": str(item.id), "role": item.role, "content": decrypt_private_text(item.content),
        "sources": decrypt_private_json(item.sources), "evidence": decrypt_private_json(item.evidence),
        "created_at": item.created_at.isoformat(),
    }


@router.get("/discoveries")
def list_saved_discoveries(
    limit: int = Query(default=50, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(SavedDiscovery).where(SavedDiscovery.user_id == user.id)
        .order_by(SavedDiscovery.saved_at.desc()).limit(limit)
    ).all()
    return {"items": [_discovery_dict(row) for row in rows]}


@router.post("/discoveries", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def save_discovery(
    payload: SavedDiscoveryCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = db.scalar(select(SavedDiscovery).where(
        SavedDiscovery.user_id == user.id,
        SavedDiscovery.source == payload.source,
        SavedDiscovery.source_url == payload.source_url,
    ))
    if existing:
        return {"item": _discovery_dict(existing), "already_saved": True}
    item = SavedDiscovery(user_id=user.id, **payload.model_dump())
    db.add(item)
    create_notification(db, user.id, "library", "Discovery saved", f"{payload.title[:160]} was added to your ASTRA library.", {"route": "account", "section": "discoveries"})
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(SavedDiscovery).where(
            SavedDiscovery.user_id == user.id,
            SavedDiscovery.source == payload.source,
            SavedDiscovery.source_url == payload.source_url,
        ))
        if existing is None:
            raise
        return {"item": _discovery_dict(existing), "already_saved": True}
    db.refresh(item)
    return {"item": _discovery_dict(item), "already_saved": False}


@router.delete("/discoveries/{discovery_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_csrf)])
def delete_saved_discovery(
    discovery_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = _owned_or_404(db, SavedDiscovery, discovery_id, user.id)
    db.delete(item)
    db.commit()
    return None


@router.get("/events")
def list_saved_events(
    limit: int = Query(default=50, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(SavedEvent).where(SavedEvent.user_id == user.id)
        .order_by(SavedEvent.saved_at.desc()).limit(limit)
    ).all()
    return {"items": [_event_dict(row) for row in rows]}


@router.post("/events", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def save_event(
    payload: SavedEventCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = db.scalar(select(SavedEvent).where(
        SavedEvent.user_id == user.id,
        SavedEvent.source == payload.source,
        SavedEvent.event_key == payload.event_key,
    ))
    if existing:
        return {"item": _event_dict(existing), "already_saved": True}
    item = SavedEvent(user_id=user.id, **payload.model_dump())
    db.add(item)
    create_notification(db, user.id, "observing", "Sky event saved", f"{payload.event_name[:160]} was added to your observing list.", {"route": "account", "section": "events"})
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(SavedEvent).where(
            SavedEvent.user_id == user.id,
            SavedEvent.source == payload.source,
            SavedEvent.event_key == payload.event_key,
        ))
        if existing is None:
            raise
        return {"item": _event_dict(existing), "already_saved": True}
    db.refresh(item)
    return {"item": _event_dict(item), "already_saved": False}


@router.delete("/events/{event_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_csrf)])
def delete_saved_event(
    event_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = _owned_or_404(db, SavedEvent, event_id, user.id)
    db.delete(item)
    db.commit()
    return None


@router.get("/preferences")
def get_preferences(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    record = db.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
    return {"settings": record.settings if record else {}, "schema_version": record.schema_version if record else 1}


@router.put("/preferences", dependencies=[Depends(require_csrf)])
def update_preferences(
    payload: PreferencesUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = db.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
    if record is None:
        record = UserPreference(user_id=user.id, settings=payload.settings, schema_version=1)
        db.add(record)
    else:
        record.settings = payload.settings
        record.updated_at = datetime.now(timezone.utc)
    if "interests" in payload.settings:
        db.execute(delete(UserInterest).where(UserInterest.user_id == user.id))
        db.add_all([
            UserInterest(user_id=user.id, interest_key=item, weight=1)
            for item in payload.settings["interests"]
        ])
    db.commit()
    return {"settings": record.settings, "schema_version": record.schema_version}


@router.get("/conversations")
def list_conversations(
    limit: int = Query(default=30, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(Conversation).where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc()).limit(limit)
    ).all()
    return {"items": [{
        "id": str(row.id), "title": decrypt_private_text(row.title),
        "created_at": row.created_at.isoformat(), "updated_at": row.updated_at.isoformat(),
    } for row in rows]}


@router.post("/conversations", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def create_conversation(
    payload: ConversationCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conversation = Conversation(user_id=user.id, title=encrypt_private_text(payload.title))
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return {"id": str(conversation.id), "title": payload.title}


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: uuid.UUID,
    limit: int = Query(default=100, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conversation = _owned_or_404(db, Conversation, conversation_id, user.id)
    messages = db.scalars(
        select(Message).where(Message.conversation_id == conversation.id)
        .order_by(Message.created_at.asc(), Message.id.asc()).limit(limit)
    ).all()
    return {
        "id": str(conversation.id), "title": decrypt_private_text(conversation.title),
        "messages": [_message_dict(item) for item in messages],
    }


@router.post("/conversations/{conversation_id}/messages", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def add_conversation_message(
    conversation_id: uuid.UUID,
    payload: MessageCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conversation = _owned_or_404(db, Conversation, conversation_id, user.id)
    message = Message(
        conversation_id=conversation.id,
        role=payload.role,
        content=encrypt_private_text(payload.content),
        sources=encrypt_private_json(payload.sources),
        evidence=encrypt_private_json(payload.evidence),
    )
    db.add(message)
    conversation.updated_at = datetime.now(timezone.utc)
    if payload.role == "user" and not conversation.title:
        conversation.title = encrypt_private_text(payload.content[:157] + ("..." if len(payload.content) > 160 else ""))
    db.commit()
    db.refresh(message)
    return {"message": _message_dict(message)}


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_csrf)])
def delete_conversation(
    conversation_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conversation = _owned_or_404(db, Conversation, conversation_id, user.id)
    db.delete(conversation)
    db.commit()
    return None



@router.get("/privacy/export")
def export_personal_data(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return a portable JSON copy of account-owned data without credentials."""
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    preferences = db.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
    discoveries = db.scalars(select(SavedDiscovery).where(SavedDiscovery.user_id == user.id)).all()
    events = db.scalars(select(SavedEvent).where(SavedEvent.user_id == user.id)).all()
    conversations = db.scalars(
        select(Conversation).where(Conversation.user_id == user.id)
        .order_by(Conversation.created_at.asc())
    ).all()
    conversation_ids = [item.id for item in conversations]
    interactions = db.scalars(
        select(ContentInteraction).where(ContentInteraction.user_id == user.id)
        .order_by(ContentInteraction.created_at.asc())
    ).all()
    interests = db.scalars(
        select(UserInterest).where(UserInterest.user_id == user.id)
        .order_by(UserInterest.interest_key.asc())
    ).all()
    notifications = db.scalars(
        select(UserNotification).where(UserNotification.user_id == user.id)
        .order_by(UserNotification.created_at.asc())
    ).all()
    messages = db.scalars(
        select(Message).where(Message.conversation_id.in_(conversation_ids))
        .order_by(Message.created_at.asc(), Message.id.asc())
    ).all() if conversation_ids else []

    export = {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "format_version": 1,
        "account": {
            "id": str(user.id),
            "email": user.email,
            "email_verified_at": user.email_verified_at.isoformat() if user.email_verified_at else None,
            "created_at": user.created_at.isoformat(),
            "display_name": profile.display_name if profile else None,
        },
        "preferences": preferences.settings if preferences else {},
        "saved_discoveries": [_discovery_dict(item) for item in discoveries],
        "saved_events": [_event_dict(item) for item in events],
        "content_interactions": [{
            "content_id": str(item.content_id),
            "interaction_type": item.interaction_type,
            "created_at": item.created_at.isoformat(),
        } for item in interactions],
        "interests": [item.interest_key for item in interests],
        "notifications": [{
            "type": item.notification_type,
            "title": item.title,
            "body": item.body,
            "created_at": item.created_at.isoformat(),
            "read_at": item.read_at.isoformat() if item.read_at else None,
        } for item in notifications],
        "conversations": [{
            "id": str(item.id),
            "title": decrypt_private_text(item.title),
            "created_at": item.created_at.isoformat(),
            "updated_at": item.updated_at.isoformat(),
            "messages": [_message_dict(message) for message in messages if message.conversation_id == item.id],
        } for item in conversations],
    }
    return JSONResponse(
        content=export,
        headers={"Cache-Control": "no-store", "Content-Disposition": 'attachment; filename="astra-personal-data.json"'},
    )


@router.post("/delete", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_csrf)])
def delete_account(
    payload: AccountDeletionRequest,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Permanently remove an account after password re-authentication."""
    from app.auth.security import verify_password

    if payload.confirmation != "DELETE MY ACCOUNT" or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=403, detail="Account deletion confirmation failed.")

    conversation_ids = select(Conversation.id).where(Conversation.user_id == user.id)
    db.execute(delete(Message).where(Message.conversation_id.in_(conversation_ids)))
    for model in (
        UserSession,
        AuthToken,
        SavedDiscovery,
        SavedEvent,
        Conversation,
        UserPreference,
        UserProfile,
        UserNotification,
        UserInterest,
        ContentInteraction,
        PrivacyRequest,
        ConsentRecord,
        SecurityAuditEvent,
    ):
        db.execute(delete(model).where(model.user_id == user.id))
    db.delete(user)
    db.commit()

    settings = cookie_settings()
    response.delete_cookie(SESSION_COOKIE_NAME, path=settings["path"], domain=settings.get("domain"), secure=settings["secure"], httponly=True, samesite=settings["samesite"])
    response.delete_cookie(CSRF_COOKIE_NAME, path=settings["path"], domain=settings.get("domain"), secure=settings["secure"], httponly=False, samesite=settings["samesite"])
    return None



@router.get("/interactions")
def list_content_interactions(
    interaction_type: str | None = Query(default=None, pattern="^(like|bookmark|view)$"),
    limit: int = Query(default=100, ge=1, le=250),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(ContentInteraction).where(ContentInteraction.user_id == user.id)
    if interaction_type:
        query = query.where(ContentInteraction.interaction_type == interaction_type)
    rows = db.scalars(query.order_by(ContentInteraction.created_at.desc()).limit(limit)).all()
    return {"items": [{
        "id": str(row.id),
        "content_id": str(row.content_id),
        "interaction_type": row.interaction_type,
        "created_at": row.created_at.isoformat(),
    } for row in rows]}


@router.post("/content/{content_id}/interactions", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def create_content_interaction(
    content_id: uuid.UUID,
    payload: ContentInteractionCreate,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    content = db.scalar(select(ContentItem.id).where(
        ContentItem.id == content_id,
        ContentItem.content_status == "published",
    ))
    if content is None:
        raise HTTPException(status_code=404, detail="Content not found.")

    if payload.interaction_type in {"like", "bookmark"}:
        existing = db.scalar(select(ContentInteraction).where(
            ContentInteraction.user_id == user.id,
            ContentInteraction.content_id == content_id,
            ContentInteraction.interaction_type == payload.interaction_type,
        ))
        if existing:
            response.status_code = status.HTTP_200_OK
            return {"id": str(existing.id), "already_recorded": True}

    interaction = ContentInteraction(
        user_id=user.id,
        content_id=content_id,
        interaction_type=payload.interaction_type,
    )
    db.add(interaction)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if payload.interaction_type in {"like", "bookmark"}:
            existing = db.scalar(select(ContentInteraction).where(
                ContentInteraction.user_id == user.id,
                ContentInteraction.content_id == content_id,
                ContentInteraction.interaction_type == payload.interaction_type,
            ))
            if existing:
                response.status_code = status.HTTP_200_OK
                return {"id": str(existing.id), "already_recorded": True}
        raise
    db.refresh(interaction)
    return {"id": str(interaction.id), "already_recorded": False}


@router.delete("/content/{content_id}/interactions/{interaction_type}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_csrf)])
def delete_content_interaction(
    content_id: uuid.UUID,
    interaction_type: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if interaction_type not in {"like", "bookmark", "view"}:
        raise HTTPException(status_code=422, detail="Unsupported interaction type.")
    interaction = db.scalar(select(ContentInteraction).where(
        ContentInteraction.user_id == user.id,
        ContentInteraction.content_id == content_id,
        ContentInteraction.interaction_type == interaction_type,
    ).order_by(ContentInteraction.created_at.desc()))
    if interaction is None:
        raise HTTPException(status_code=404, detail="Interaction not found.")
    db.delete(interaction)
    db.commit()
    return None


@router.get("/interests")
def get_user_interests(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(UserInterest).where(
        UserInterest.user_id == user.id
    ).order_by(UserInterest.interest_key.asc())).all()
    return {"interests": [row.interest_key for row in rows]}


@router.put("/interests", dependencies=[Depends(require_csrf)])
def replace_user_interests(
    payload: UserInterestsUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        db.execute(delete(UserInterest).where(UserInterest.user_id == user.id))
        db.add_all([
            UserInterest(user_id=user.id, interest_key=interest, weight=1)
            for interest in payload.interests
        ])
        preferences = db.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
        if preferences is None:
            preferences = UserPreference(user_id=user.id, settings={"interests": payload.interests})
            db.add(preferences)
        else:
            settings = dict(preferences.settings or {})
            settings["interests"] = payload.interests
            preferences.settings = settings
            preferences.updated_at = datetime.now(timezone.utc)
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=503, detail="ASTRA could not update your interests. Please try again.")
    return {"interests": payload.interests}



@router.get("/notifications")
def list_user_notifications(
    unread_only: bool = False,
    limit: int = Query(default=50, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(UserNotification).where(UserNotification.user_id == user.id)
    if unread_only:
        query = query.where(UserNotification.read_at.is_(None))
    rows = db.scalars(query.order_by(UserNotification.created_at.desc()).limit(limit)).all()
    return {"items": [{
        "id": str(row.id),
        "type": row.notification_type,
        "title": row.title,
        "body": row.body,
        "payload": row.payload,
        "created_at": row.created_at.isoformat(),
        "read_at": row.read_at.isoformat() if row.read_at else None,
    } for row in rows]}


@router.post("/notifications/read-all", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_csrf)])
def mark_all_notifications_read(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.execute(
        UserNotification.__table__.update()
        .where(UserNotification.user_id == user.id, UserNotification.read_at.is_(None))
        .values(read_at=datetime.now(timezone.utc))
    )
    db.commit()
    return None


@router.post("/notifications/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_csrf)])
def mark_notification_read(
    notification_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notification = db.scalar(select(UserNotification).where(
        UserNotification.id == notification_id,
        UserNotification.user_id == user.id,
    ))
    if notification is None:
        raise HTTPException(status_code=404, detail="Notification not found.")
    if notification.read_at is None:
        notification.read_at = datetime.now(timezone.utc)
        db.commit()
    return None
