import uuid

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.deps import require_verified_user
from app.core.rate_limit import enforce_rate_limit
from app.db.session import get_db
from app.integrations.llm.registry import get_ai_runtime_status
from app.models.auth import User
from app.schemas.ai import (
    ConversationCreateRequest,
    ConversationCreateResponse,
    ConversationListResponse,
    ConversationUpdateRequest,
    MessageCreateRequest,
    MessageListResponse,
    ResumeAnalysisListResponse,
    ResumeAnalysisResponse,
    ResumeTailorRequest,
    ResumeTailorResponse,
    SendMessageResponse,
)
from app.schemas.health import MetaInfo
from app.services import ai_service, resume_service

router = APIRouter(tags=["ai-assistant-and-resumes"])


def _req_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


@router.get("/ai/status", status_code=status.HTTP_200_OK)
def get_ai_status(
    request: Request,
    current_user: User = Depends(require_verified_user),
) -> dict[str, object]:
    """Return active AI provider readiness (without exposing keys) for UI disclosure."""
    return {
        "data": get_ai_runtime_status(bool(current_user.ai_data_consent)),
        "meta": MetaInfo(request_id=_req_id(request)),
    }


@router.post(
    "/ai/conversations",
    response_model=ConversationCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    payload: ConversationCreateRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> ConversationCreateResponse:
    """Create a consent-aware AI Career Assistant conversation thread."""
    enforce_rate_limit(
        request,
        scope="ai_chat",
        limit=20,
        window_seconds=3600,
        identifier=str(current_user.id),
    )
    conv = ai_service.create_conversation(db, current_user, payload)
    return ConversationCreateResponse(data=conv, meta=MetaInfo(request_id=_req_id(request)))


@router.get(
    "/ai/conversations",
    response_model=ConversationListResponse,
    status_code=status.HTTP_200_OK,
)
def list_conversations(
    request: Request,
    archived: bool | None = Query(default=None),
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> ConversationListResponse:
    """List the student's AI Career Assistant conversations."""
    items = ai_service.list_conversations(db, current_user, archived=archived)
    return ConversationListResponse(data=items, meta=MetaInfo(request_id=_req_id(request)))


@router.patch(
    "/ai/conversations/{conversation_id}",
    response_model=ConversationCreateResponse,
    status_code=status.HTTP_200_OK,
)
def update_conversation(
    conversation_id: uuid.UUID,
    payload: ConversationUpdateRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> ConversationCreateResponse:
    """Archive, unarchive, or rename an owned AI Career Assistant conversation."""
    conv = ai_service.update_conversation(db, current_user, conversation_id, payload)
    return ConversationCreateResponse(data=conv, meta=MetaInfo(request_id=_req_id(request)))


@router.delete(
    "/ai/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_conversation(
    conversation_id: uuid.UUID,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> None:
    """Permanently delete an owned AI Career Assistant conversation and its messages."""
    ai_service.delete_conversation(db, current_user, conversation_id)


@router.get(
    "/ai/conversations/{conversation_id}/messages",
    response_model=MessageListResponse,
    status_code=status.HTTP_200_OK,
)
def get_conversation_messages(
    conversation_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> MessageListResponse:
    """Retrieve persisted messages for an owned AI conversation."""
    detail = ai_service.get_conversation_detail(db, current_user, conversation_id)
    return MessageListResponse(data=detail, meta=MetaInfo(request_id=_req_id(request)))


@router.post(
    "/ai/conversations/{conversation_id}/messages",
    response_model=SendMessageResponse,
    status_code=status.HTTP_200_OK,
)
def send_conversation_message(
    conversation_id: uuid.UUID,
    payload: MessageCreateRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> SendMessageResponse:
    """Send a prompt to the consent-gated AI Career Assistant."""
    enforce_rate_limit(
        request,
        scope="ai_chat",
        limit=20,
        window_seconds=3600,
        identifier=str(current_user.id),
    )
    result = ai_service.send_message(db, current_user, conversation_id, payload.content)
    return SendMessageResponse(data=result, meta=MetaInfo(request_id=_req_id(request)))


@router.post("/ai/conversations/{conversation_id}/messages/stream")
def stream_conversation_message(
    conversation_id: uuid.UUID,
    payload: MessageCreateRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Stream AI Career Assistant response tokens incrementally via Server-Sent Events."""
    enforce_rate_limit(
        request,
        scope="ai_chat",
        limit=20,
        window_seconds=3600,
        identifier=str(current_user.id),
    )
    stream = ai_service.stream_message_events(db, current_user, conversation_id, payload.content)
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post(
    "/resumes/analyze",
    response_model=ResumeAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
)
async def analyze_resume(
    request: Request,
    file: UploadFile = File(...),
    target_career_id: str | None = Form(default=None),
    retain_pdf: bool = Form(default=False),
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> ResumeAnalysisResponse:
    """Upload a PDF resume (<= 5 MB) for PyMuPDF + spaCy skill extraction."""
    enforce_rate_limit(
        request,
        scope="resume_analyze",
        limit=10,
        window_seconds=3600,
        identifier=str(current_user.id),
    )
    file_bytes = await file.read()
    analysis = resume_service.analyze_resume_pdf(
        db,
        current_user,
        file_bytes=file_bytes,
        filename=file.filename or "resume.pdf",
        target_career_identifier=target_career_id,
        retain_pdf=retain_pdf,
    )
    return ResumeAnalysisResponse(data=analysis, meta=MetaInfo(request_id=_req_id(request)))


@router.get(
    "/resumes/analyses",
    response_model=ResumeAnalysisListResponse,
    status_code=status.HTTP_200_OK,
)
def list_resumes(
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> ResumeAnalysisListResponse:
    """List saved resume analysis summaries for the current student."""
    items = resume_service.list_resume_analyses(db, current_user)
    return ResumeAnalysisListResponse(data=items, meta=MetaInfo(request_id=_req_id(request)))


@router.delete("/resumes/analyses/{analysis_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(
    analysis_id: uuid.UUID,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete an owned resume analysis and any retained private PDF object."""
    resume_service.delete_resume_analysis(db, current_user, analysis_id)


@router.post(
    "/resumes/tailor",
    response_model=ResumeTailorResponse,
    status_code=status.HTTP_200_OK,
)
def tailor_resume(
    payload: ResumeTailorRequest,
    request: Request,
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> ResumeTailorResponse:
    """Generate a tailored, ATS-ready resume integrating selected target role skills."""
    enforce_rate_limit(
        request,
        scope="resume_tailor",
        limit=20,
        window_seconds=3600,
        identifier=str(current_user.id),
    )
    tailored = resume_service.tailor_resume(db, current_user, payload)
    return ResumeTailorResponse(data=tailored, meta=MetaInfo(request_id=_req_id(request)))
