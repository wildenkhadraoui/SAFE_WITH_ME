"""Local AI Assistant REST API endpoints powered by Ollama (qwen2.5:1.5b)."""

from __future__ import annotations

import hmac
from dataclasses import asdict

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.models.ai import AIConversation
from app.rag.service import RAGService
from app.schemas.ai import (
    AIAnalysisResponse,
    AIChatRequest,
    AIContextAnalysisRequest,
    AIConversationDetail,
    AIConversationSummary,
    AIHealthResponse,
    AIModelInfoResponse,
    AIRiskExplainRequest,
)
from app.security.deps import require_permission
from app.services.ai.ai_service import AIService

router = APIRouter(
    prefix="/ai",
    tags=["Local AI Assistant"],
    dependencies=[Depends(require_permission("ai:read"))],
)


def get_ai_service() -> AIService:
    """Dependency factory allowing clean overrides in tests."""
    return AIService()


def verify_optional_ai_key(
    x_ai_api_key: str | None = Header(default=None, alias="X-AI-API-Key"),
) -> None:
    """
    Optional server-side API key guard for AI endpoints.
    If AI_OPTIONAL_API_KEY is unset (local dev default), access is permitted.
    If set, callers must provide a matching X-AI-API-Key header.
    """
    expected = get_settings().ai_optional_api_key.strip()
    if not expected:
        return
    if not x_ai_api_key or not hmac.compare_digest(x_ai_api_key, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-AI-API-Key header.",
        )


@router.get("/health", response_model=AIHealthResponse, summary="Ollama connection and model health")
def ai_health(service: AIService = Depends(get_ai_service)) -> AIHealthResponse:
    health = service.get_health()
    return AIHealthResponse(
        ai_enabled=service.settings.ai_enabled,
        reachable=health.reachable,
        runtime="ollama",
        base_url=health.base_url,
        configured_model=health.configured_model,
        model_available=health.model_available,
        status=health.status,  # type: ignore[arg-type]
        message=health.message,
        autonomous_actions_allowed=False,
        active_model_info=(
            AIModelInfoResponse(**asdict(health.active_model_info))
            if health.active_model_info
            else None
        ),
        models=[AIModelInfoResponse(**asdict(m)) for m in health.models],
    )


@router.get("/models", response_model=list[AIModelInfoResponse], summary="List local Ollama models")
def list_ai_models(service: AIService = Depends(get_ai_service)) -> list[AIModelInfoResponse]:
    health = service.get_health()
    return [AIModelInfoResponse(**asdict(m)) for m in health.models]


@router.post(
    "/chat",
    response_model=AIAnalysisResponse,
    dependencies=[Depends(verify_optional_ai_key), Depends(require_permission("ai:use"))],
    summary="Chat with the local SAFE_WITH_ME defensive SOC assistant",
)
def ai_chat(
    payload: AIChatRequest,
    db: Session = Depends(get_db),
    service: AIService = Depends(get_ai_service),
) -> AIAnalysisResponse:
    result = service.chat(
        db,
        message=payload.message,
        conversation_id=payload.conversation_id,
        include_platform_context=payload.include_platform_context,
    )
    return AIAnalysisResponse(**result)


@router.post(
    "/explain/event/{event_id}",
    response_model=AIAnalysisResponse,
    dependencies=[Depends(verify_optional_ai_key), Depends(require_permission("ai:use"))],
    summary="Explain a persisted security event using observed evidence",
)
def ai_explain_event(
    event_id: str,
    payload: AIContextAnalysisRequest | None = None,
    db: Session = Depends(get_db),
    service: AIService = Depends(get_ai_service),
) -> AIAnalysisResponse:
    result = service.explain_event(
        db,
        event_id=event_id,
        conversation_id=payload.conversation_id if payload else None,
    )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Security event not found.",
        )
    return AIAnalysisResponse(**result)


@router.post(
    "/analyze/alert/{alert_id}",
    response_model=AIAnalysisResponse,
    dependencies=[Depends(verify_optional_ai_key), Depends(require_permission("ai:use"))],
    summary="Analyze a detection alert with rule, MITRE, and risk context",
)
def ai_analyze_alert(
    alert_id: str,
    payload: AIContextAnalysisRequest | None = None,
    db: Session = Depends(get_db),
    service: AIService = Depends(get_ai_service),
) -> AIAnalysisResponse:
    rag_svc = RAGService() if service.settings.rag_enabled else None
    result = service.analyze_alert(
        db,
        alert_id=alert_id,
        conversation_id=payload.conversation_id if payload else None,
        rag_service=rag_svc,
    )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found.",
        )
    return AIAnalysisResponse(**result)


@router.post(
    "/summarize/incident/{incident_id}",
    response_model=AIAnalysisResponse,
    dependencies=[Depends(verify_optional_ai_key), Depends(require_permission("ai:use"))],
    summary="Summarize a correlated incident and its timeline",
)
def ai_summarize_incident(
    incident_id: str,
    payload: AIContextAnalysisRequest | None = None,
    db: Session = Depends(get_db),
    service: AIService = Depends(get_ai_service),
) -> AIAnalysisResponse:
    result = service.summarize_incident(
        db,
        incident_id=incident_id,
        conversation_id=payload.conversation_id if payload else None,
    )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Correlated incident not found.",
        )
    return AIAnalysisResponse(**result)


@router.post(
    "/explain/risk",
    response_model=AIAnalysisResponse,
    dependencies=[Depends(verify_optional_ai_key), Depends(require_permission("ai:use"))],
    summary="Explain an existing EGAP risk score breakdown",
)
def ai_explain_risk(
    payload: AIRiskExplainRequest,
    db: Session = Depends(get_db),
    service: AIService = Depends(get_ai_service),
) -> AIAnalysisResponse:
    result = service.explain_risk(
        db,
        target_type=payload.target_type,
        target_id=payload.target_id,
        conversation_id=payload.conversation_id,
    )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{payload.target_type.capitalize()} not found.",
        )
    return AIAnalysisResponse(**result)


@router.get(
    "/conversations",
    response_model=list[AIConversationSummary],
    dependencies=[Depends(verify_optional_ai_key)],
    summary="List recent AI assistant conversations",
)
def list_conversations(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    service: AIService = Depends(get_ai_service),
) -> list[AIConversationSummary]:
    rows = service.list_conversations(db, limit=limit)
    return [AIConversationSummary.model_validate(r) for r in rows]


@router.get(
    "/conversations/{conversation_id}",
    response_model=AIConversationDetail,
    dependencies=[Depends(verify_optional_ai_key)],
    summary="Get a persisted conversation and its message history",
)
def get_conversation(
    conversation_id: str,
    db: Session = Depends(get_db),
) -> AIConversationDetail:
    conv = db.scalar(select(AIConversation).where(AIConversation.id == conversation_id))
    if conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    return AIConversationDetail.model_validate(conv)


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_optional_ai_key)],
    summary="Delete a saved AI conversation",
)
def delete_conversation(
    conversation_id: str,
    db: Session = Depends(get_db),
) -> None:
    conv = db.scalar(select(AIConversation).where(AIConversation.id == conversation_id))
    if conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    db.delete(conv)
    db.commit()
