"""Pydantic schemas for SAFE_WITH_ME Phase 4 local AI endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AIModelInfoResponse(BaseModel):
    name: str
    size_bytes: int | None = None
    parameter_size: str | None = None
    quantization_level: str | None = None
    family: str | None = None
    context_length: int | None = None
    format: str | None = None
    capabilities: list[str] = Field(default_factory=list)
    modified_at: str | None = None


class AIHealthResponse(BaseModel):
    ai_enabled: bool
    reachable: bool
    runtime: Literal["ollama"] = "ollama"
    base_url: str
    configured_model: str
    model_available: bool
    status: Literal["ready", "disabled", "unavailable", "timeout", "model_missing"]
    message: str
    autonomous_actions_allowed: bool = False
    active_model_info: AIModelInfoResponse | None = None
    models: list[AIModelInfoResponse] = Field(default_factory=list)


class AIChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = Field(default=None, max_length=64)
    include_platform_context: bool = True


class AIContextAnalysisRequest(BaseModel):
    conversation_id: str | None = Field(default=None, max_length=64)


class AIRiskExplainRequest(BaseModel):
    target_type: Literal["alert", "incident"]
    target_id: str = Field(min_length=1, max_length=64)
    conversation_id: str | None = Field(default=None, max_length=64)


class StructuredAIOutput(BaseModel):
    summary: str
    observed_evidence: list[str]
    retrieved_knowledge: list[str] = Field(default_factory=list)
    ai_interpretation: str
    uncertainty: list[str]
    suggested_next_steps: list[str]
    confidence_note: str
    human_review_required: bool = True


class AIAnalysisResponse(BaseModel):
    conversation_id: str
    message_id: str
    context_type: str
    context_id: str | None
    model_name: str
    fallback_used: bool
    parsed_json: bool
    latency_ms: float | None
    response: StructuredAIOutput
    observed_evidence_raw: dict[str, Any] | None = None
    citations: list[dict[str, Any]] = Field(default_factory=list)
    created_at: str


class AIMessageItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    role: str
    content: str
    structured_response: dict[str, Any] | None = None
    observed_evidence: dict[str, Any] | None = None
    model_name: str | None = None
    fallback_used: bool
    latency_ms: float | None = None
    created_at: datetime


class AIConversationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    context_type: str
    context_id: str | None = None
    model_name: str
    created_at: datetime
    updated_at: datetime


class AIConversationDetail(AIConversationSummary):
    messages: list[AIMessageItem] = Field(default_factory=list)
