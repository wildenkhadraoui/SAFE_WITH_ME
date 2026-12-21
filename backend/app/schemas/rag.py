"""Pydantic schemas for Phase 5 RAG & Knowledge Intelligence APIs."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class EmbeddingHealthSchema(BaseModel):
    model_name: str
    device: str
    loaded: bool
    available: bool
    dimension: int | None = None
    status: str
    message: str


class VectorStoreHealthSchema(BaseModel):
    persist_dir: str
    collection_name: str
    available: bool
    status: str
    chunk_count: int
    message: str


class RAGHealthResponse(BaseModel):
    rag_enabled: bool
    status: Literal["ready", "disabled", "degraded"]
    embedding: EmbeddingHealthSchema
    vector_store: VectorStoreHealthSchema
    database_documents: int
    database_chunks: int
    config: dict[str, Any]


class KnowledgeChunkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    document_id: str
    chunk_index: int
    content: str
    page_number: int | None = None
    section: str | None = None
    chunk_metadata: dict[str, Any]


class KnowledgeDocumentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    title: str
    source_type: str
    source_reference: str | None = None
    file_format: str
    file_size_bytes: int
    content_hash: str
    status: str
    chunk_count: int
    error_message: str | None = None
    doc_metadata: dict[str, Any]
    ingested_at: datetime


class KnowledgeDocumentDetail(KnowledgeDocumentSummary):
    chunks: list[KnowledgeChunkResponse] = Field(default_factory=list)


class RAGUploadResponse(BaseModel):
    status: Literal["indexed", "duplicate", "failed"]
    duplicate: bool
    message: str
    document: KnowledgeDocumentSummary


class RAGSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    mode: Literal["hybrid", "semantic", "keyword"] = "hybrid"
    top_k: int = Field(default=5, ge=1, le=20)
    min_score: float = Field(default=0.15, ge=0.0, le=1.0)
    source_type: str | None = None
    document_id: str | None = None


class RetrievedChunkResponse(BaseModel):
    chunk_id: str
    document_id: str
    filename: str
    title: str
    source_type: str
    source_reference: str | None = None
    page_number: int | None = None
    section: str | None = None
    chunk_index: int
    content: str
    score: float
    vector_score: float | None = None
    keyword_score: float | None = None
    retrieval_mode: str


class RAGSearchResponse(BaseModel):
    query: str
    mode: str
    total: int
    results: list[RetrievedChunkResponse]


class RAGChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = Field(default=None, max_length=64)
    use_rag: bool = True
    retrieval_mode: Literal["hybrid", "semantic", "keyword"] = "hybrid"
    top_k: int = Field(default=4, ge=1, le=12)
    source_type: str | None = None
    include_platform_context: bool = True


class RAGStatsResponse(BaseModel):
    total_documents: int
    total_chunks: int
    by_status: dict[str, int]
    by_source_type: dict[str, int]
    recent_documents: list[dict[str, Any]]
