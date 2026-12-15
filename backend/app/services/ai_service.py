import json
import uuid
from collections.abc import Iterator

import httpx
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.integrations.llm.base import LLMContext, LLMMessage
from app.integrations.llm.registry import (
    generate_assistant_reply,
    resolve_active_provider_label,
    stream_assistant_reply,
)
from app.models.ai import AIConversation, AIMessage
from app.models.auth import User
from app.models.career import Career, CareerSkill
from app.models.profile import StudentProfile, StudentSkill
from app.schemas.ai import (
    AIConversationDetail,
    AIConversationSummary,
    AIMessageRead,
    ConversationCreateRequest,
    ConversationUpdateRequest,
    SendMessageResult,
)
from app.services.career_seed import ensure_default_careers


def _resolve_optional_career(db: Session, identifier: str | None) -> Career | None:
    if not identifier or not identifier.strip():
        return None
    ensure_default_careers(db)
    raw = identifier.strip()
    try:
        cid = uuid.UUID(raw)
        career = db.scalar(
            select(Career)
            .options(joinedload(Career.skills).joinedload(CareerSkill.skill))
            .where(Career.id == cid, Career.is_active.is_(True))
        )
    except ValueError:
        career = db.scalar(
            select(Career)
            .options(joinedload(Career.skills).joinedload(CareerSkill.skill))
            .where(Career.slug == raw.lower(), Career.is_active.is_(True))
        )
    if career is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target career not found")
    return career


def _build_minimized_context(
    db: Session,
    user: User,
    career: Career | None,
) -> LLMContext | None:
    """Build non-PII context ONLY when user.ai_data_consent is explicitly enabled."""
    if not user.ai_data_consent:
        return None

    profile = db.scalar(
        select(StudentProfile)
        .options(joinedload(StudentProfile.skills).joinedload(StudentSkill.skill))
        .where(StudentProfile.user_id == user.id)
    )

    skills: list[str] = []
    interests: list[str] = []
    education_level: str | None = None
    if profile is not None:
        education_level = profile.education_level
        skills = [entry.skill.name for entry in profile.skills if entry.skill]
        interests = [str(item) for item in (profile.interests or [])]

    target_title: str | None = None
    required_names: list[str] = []
    missing_names: list[str] = []
    if career is not None:
        target_title = career.title
        student_lower = {s.lower() for s in skills}
        for cs in career.skills:
            if cs.skill and cs.skill.name:
                required_names.append(cs.skill.name)
                if cs.skill.name.lower() not in student_lower:
                    missing_names.append(cs.skill.name)

    return LLMContext(
        education_level=education_level,
        skills=skills,
        interests=interests,
        target_career_title=target_title,
        target_career_required_skills=required_names,
        target_career_missing_skills=missing_names,
    )


def _serialize_conversation_summary(
    conv: AIConversation, user: User
) -> AIConversationSummary:
    return AIConversationSummary(
        id=conv.id,
        title=conv.title,
        career_id=conv.career_id,
        career_title=conv.career.title if conv.career else None,
        used_profile_context=conv.used_profile_context,
        is_archived=bool(conv.is_archived),
        active_provider_mode=resolve_active_provider_label(user.ai_data_consent),
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


def create_conversation(
    db: Session, user: User, payload: ConversationCreateRequest
) -> AIConversationSummary:
    """Create a user-owned AI Career Assistant conversation thread."""
    career = _resolve_optional_career(db, payload.career_id)
    conv = AIConversation(
        user_id=user.id,
        title=payload.title.strip(),
        career_id=career.id if career else None,
        used_profile_context=bool(user.ai_data_consent),
    )
    db.add(conv)
    db.commit()
    loaded = db.scalar(
        select(AIConversation)
        .options(joinedload(AIConversation.career))
        .where(AIConversation.id == conv.id)
    )
    assert loaded is not None
    return _serialize_conversation_summary(loaded, user)


def list_conversations(
    db: Session,
    user: User,
    *,
    archived: bool | None = None,
) -> list[AIConversationSummary]:
    """List AI conversations belonging strictly to the authenticated student."""
    stmt = (
        select(AIConversation)
        .options(joinedload(AIConversation.career))
        .where(AIConversation.user_id == user.id)
    )
    if archived is not None:
        stmt = stmt.where(AIConversation.is_archived.is_(archived))
    rows = list(db.scalars(stmt.order_by(AIConversation.updated_at.desc())).all())
    return [_serialize_conversation_summary(row, user) for row in rows]


def update_conversation(
    db: Session,
    user: User,
    conversation_id: uuid.UUID,
    payload: ConversationUpdateRequest,
) -> AIConversationSummary:
    """Update thread title or archive status for an owned AI conversation."""
    conv = _get_owned_conversation(db, user, conversation_id)
    if payload.title is not None:
        cleaned = payload.title.strip()
        if not cleaned:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Conversation title cannot be blank",
            )
        conv.title = cleaned
    if payload.is_archived is not None:
        conv.is_archived = payload.is_archived
    db.commit()
    db.refresh(conv)
    return _serialize_conversation_summary(conv, user)


def delete_conversation(
    db: Session,
    user: User,
    conversation_id: uuid.UUID,
) -> None:
    """Permanently delete an owned AI conversation and its messages."""
    conv = _get_owned_conversation(db, user, conversation_id)
    db.delete(conv)
    db.commit()


def _get_owned_conversation(
    db: Session, user: User, conversation_id: uuid.UUID
) -> AIConversation:
    conv = db.scalar(
        select(AIConversation)
        .options(
            joinedload(AIConversation.career)
            .joinedload(Career.skills)
            .joinedload(CareerSkill.skill),
            joinedload(AIConversation.messages),
        )
        .where(AIConversation.id == conversation_id)
    )
    if conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found"
        )
    if conv.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this conversation",
        )
    return conv


def get_conversation_detail(
    db: Session, user: User, conversation_id: uuid.UUID
) -> AIConversationDetail:
    """Retrieve a full conversation thread with persisted messages."""
    conv = _get_owned_conversation(db, user, conversation_id)
    summary = _serialize_conversation_summary(conv, user)
    messages = [
        AIMessageRead(
            id=msg.id,
            conversation_id=msg.conversation_id,
            role=msg.role,
            content=msg.content,
            provider_used=msg.provider_used,
            is_fallback=msg.is_fallback,
            tokens_used=msg.tokens_used,
            created_at=msg.created_at,
        )
        for msg in conv.messages
    ]
    return AIConversationDetail(**summary.model_dump(), messages=messages)


def send_message(
    db: Session,
    user: User,
    conversation_id: uuid.UUID,
    content: str,
    *,
    http_client: httpx.Client | None = None,
) -> SendMessageResult:
    """Persist user prompt, invoke consent-gated assistant provider, and persist reply."""
    conv = _get_owned_conversation(db, user, conversation_id)
    trimmed = content.strip()
    if not trimmed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Message content cannot be blank",
        )

    history = [LLMMessage(role=m.role, content=m.content) for m in conv.messages]
    context = _build_minimized_context(db, user, conv.career)

    user_msg = AIMessage(
        conversation_id=conv.id,
        role="user",
        content=trimmed,
        provider_used="user",
        is_fallback=False,
    )
    db.add(user_msg)
    db.flush()

    reply = generate_assistant_reply(
        ai_data_consent=bool(user.ai_data_consent),
        user_prompt=trimmed,
        history=history,
        context=context,
        http_client=http_client,
    )

    conv.used_profile_context = bool(user.ai_data_consent)
    assistant_msg = AIMessage(
        conversation_id=conv.id,
        role="assistant",
        content=reply.content,
        provider_used=reply.provider_used,
        is_fallback=reply.is_fallback,
        tokens_used=reply.tokens_used,
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return SendMessageResult(
        conversation_id=conv.id,
        user_message=AIMessageRead.model_validate(user_msg, from_attributes=True),
        assistant_message=AIMessageRead.model_validate(assistant_msg, from_attributes=True),
        used_profile_context=conv.used_profile_context,
    )


def stream_message_events(
    db: Session,
    user: User,
    conversation_id: uuid.UUID,
    content: str,
    *,
    http_client: httpx.Client | None = None,
) -> Iterator[str]:
    """Stream SSE token chunks and persist completed assistant turn cleanly."""
    conv = _get_owned_conversation(db, user, conversation_id)
    trimmed = content.strip()
    if not trimmed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Message content cannot be blank",
        )

    history = [LLMMessage(role=m.role, content=m.content) for m in conv.messages]
    context = _build_minimized_context(db, user, conv.career)

    user_msg = AIMessage(
        conversation_id=conv.id,
        role="user",
        content=trimmed,
        provider_used="user",
        is_fallback=False,
    )
    db.add(user_msg)
    db.commit()
    db.refresh(user_msg)

    user_msg_data = AIMessageRead.model_validate(user_msg, from_attributes=True).model_dump(
        mode="json"
    )
    yield f"data: {json.dumps({'type': 'user_message', 'message': user_msg_data})}\n\n"

    final_content = ""
    provider_used = "rules_demo"
    is_fallback = True
    tokens_used: int | None = None

    for event in stream_assistant_reply(
        ai_data_consent=bool(user.ai_data_consent),
        user_prompt=trimmed,
        history=history,
        context=context,
        http_client=http_client,
    ):
        if "delta" in event:
            yield f"data: {json.dumps({'type': 'chunk', 'delta': event['delta']})}\n\n"
        if "final" in event:
            final_content = str(event["final"])
            provider_used = str(event.get("provider_used") or "rules_demo")
            is_fallback = bool(event.get("is_fallback", True))
            raw_tok = event.get("tokens_used")
            tokens_used = int(raw_tok) if isinstance(raw_tok, int) else None

    conv.used_profile_context = bool(user.ai_data_consent)
    assistant_msg = AIMessage(
        conversation_id=conv.id,
        role="assistant",
        content=final_content,
        provider_used=provider_used,
        is_fallback=is_fallback,
        tokens_used=tokens_used,
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    done_payload = {
        "type": "done",
        "assistant_message": AIMessageRead.model_validate(
            assistant_msg, from_attributes=True
        ).model_dump(mode="json"),
        "used_profile_context": conv.used_profile_context,
    }
    yield f"data: {json.dumps(done_payload)}\n\n"
