"""RAG & Knowledge Intelligence REST API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session

from app.api.ai import get_ai_service, verify_optional_ai_key
from app.database.session import get_db
from app.models.rag import KnowledgeDocument
from app.rag.service import RAGService
from app.schemas.ai import AIAnalysisResponse
from app.schemas.rag import (
    KnowledgeDocumentDetail,
    KnowledgeDocumentSummary,
    RAGChatRequest,
    RAGHealthResponse,
    RAGSearchRequest,
    RAGSearchResponse,
    RAGStatsResponse,
    RAGUploadResponse,
    RetrievedChunkResponse,
)
from app.security.deps import require_permission
from app.services.ai.ai_service import AIService

router = APIRouter(
    prefix="/rag",
    tags=["RAG & Knowledge Intelligence"],
    dependencies=[Depends(require_permission("knowledge_base:read"))],
)


def get_rag_service() -> RAGService:
    """Dependency factory allowing clean overrides in automated tests."""
    return RAGService()


@router.get("/health", response_model=RAGHealthResponse, summary="RAG, embedding, and ChromaDB health")
def rag_health(
    db: Session = Depends(get_db),
    service: RAGService = Depends(get_rag_service),
) -> RAGHealthResponse:
    return RAGHealthResponse(**service.get_health(db))


@router.get("/stats", response_model=RAGStatsResponse, summary="Knowledge base statistics")
def rag_stats(
    db: Session = Depends(get_db),
    service: RAGService = Depends(get_rag_service),
) -> RAGStatsResponse:
    return RAGStatsResponse(**service.get_stats(db))


@router.post(
    "/documents/upload",
    response_model=RAGUploadResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_optional_ai_key), Depends(require_permission("knowledge_base:manage"))],
    summary="Securely upload, chunk, embed, and index a knowledge document",
)
async def upload_document(
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    source_type: str = Form(default="uploaded_document"),
    source_reference: str | None = Form(default=None),
    overwrite_if_exists: bool = Form(default=False),
    db: Session = Depends(get_db),
    service: RAGService = Depends(get_rag_service),
) -> RAGUploadResponse:
    max_bytes = service.settings.rag_max_upload_mb * 1024 * 1024
    # Bounded read prevents memory exhaustion on oversized uploads before validation.
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {service.settings.rag_max_upload_mb} MB.",
        )
    try:
        res = service.ingest_bytes(
            db,
            filename=file.filename or "document.txt",
            data=data,
            title=title,
            source_type=source_type,
            source_reference=source_reference,
            overwrite_if_exists=overwrite_if_exists,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Document ingestion failed: {exc.__class__.__name__}",
        ) from exc

    return RAGUploadResponse(
        status=res["status"],
        duplicate=res["duplicate"],
        message=res["message"],
        document=KnowledgeDocumentSummary.model_validate(res["document"]),
    )


@router.post(
    "/documents/seed",
    dependencies=[Depends(verify_optional_ai_key), Depends(require_permission("knowledge_base:manage"))],
    summary="Ingest bundled defensive playbooks, docs, detection rules, and MITRE mappings",
)
def seed_knowledge_base(
    db: Session = Depends(get_db),
    service: RAGService = Depends(get_rag_service),
) -> dict[str, Any]:
    return service.seed_default_knowledge_base(db)


@router.get(
    "/documents",
    response_model=list[KnowledgeDocumentSummary],
    summary="List indexed knowledge documents",
)
def list_documents(
    db: Session = Depends(get_db),
    q: str | None = Query(default=None, max_length=200),
    source_type: str | None = Query(default=None, max_length=64),
    status_filter: str | None = Query(default=None, alias="status", max_length=32),
) -> list[KnowledgeDocumentSummary]:
    stmt = select(KnowledgeDocument)
    if q and q.strip():
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                KnowledgeDocument.filename.ilike(pat),
                KnowledgeDocument.title.ilike(pat),
                KnowledgeDocument.source_type.ilike(pat),
            )
        )
    if source_type:
        stmt = stmt.where(KnowledgeDocument.source_type == source_type.strip().lower())
    if status_filter:
        stmt = stmt.where(KnowledgeDocument.status == status_filter.strip().lower())
    rows = db.scalars(stmt.order_by(desc(KnowledgeDocument.ingested_at))).all()
    return [KnowledgeDocumentSummary.model_validate(r) for r in rows]


@router.get(
    "/documents/{document_id}",
    response_model=KnowledgeDocumentDetail,
    summary="Get document metadata and extracted chunks",
)
def get_document(document_id: str, db: Session = Depends(get_db)) -> KnowledgeDocumentDetail:
    doc = db.scalar(select(KnowledgeDocument).where(KnowledgeDocument.id == document_id))
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return KnowledgeDocumentDetail.model_validate(doc)


@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_optional_ai_key), Depends(require_permission("knowledge_base:manage"))],
    summary="Delete a knowledge document and its vectors",
)
def delete_document(
    document_id: str,
    db: Session = Depends(get_db),
    service: RAGService = Depends(get_rag_service),
) -> None:
    deleted = service.delete_document(db, document_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")


@router.post("/search", response_model=RAGSearchResponse, summary="Semantic, keyword, or hybrid search")
def search_knowledge(
    payload: RAGSearchRequest,
    db: Session = Depends(get_db),
    service: RAGService = Depends(get_rag_service),
) -> RAGSearchResponse:
    hits = service.search(
        db,
        query=payload.query,
        mode=payload.mode,
        top_k=payload.top_k,
        min_score=payload.min_score,
        source_type=payload.source_type,
        document_id=payload.document_id,
    )
    return RAGSearchResponse(
        query=payload.query,
        mode=payload.mode,
        total=len(hits),
        results=[RetrievedChunkResponse(**h.to_dict()) for h in hits],
    )


@router.post(
    "/chat",
    response_model=AIAnalysisResponse,
    dependencies=[Depends(verify_optional_ai_key), Depends(require_permission("ai:use"))],
    summary="RAG-grounded SOC chat with citations via Ollama (qwen2.5:1.5b)",
)
def rag_chat(
    payload: RAGChatRequest,
    db: Session = Depends(get_db),
    rag_service: RAGService = Depends(get_rag_service),
    ai_service: AIService = Depends(get_ai_service),
) -> AIAnalysisResponse:
    res = ai_service.rag_chat(
        db,
        message=payload.message,
        rag_service=rag_service,
        conversation_id=payload.conversation_id,
        use_rag=payload.use_rag,
        retrieval_mode=payload.retrieval_mode,
        top_k=payload.top_k,
        source_type=payload.source_type,
        include_platform_context=payload.include_platform_context,
    )
    return AIAnalysisResponse(**res)
