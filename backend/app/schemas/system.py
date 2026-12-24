"""Pydantic schemas for health checks and platform status."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Liveness response for SAFE_WITH_ME backend."""

    status: Literal["ok"]
    app_name: str
    version: str
    phase: str
    timestamp_utc: datetime


class ReadinessResponse(BaseModel):
    """Readiness response including live database connectivity."""

    status: Literal["ready", "degraded"]
    database_connected: bool
    database_error: str | None = None
    timestamp_utc: datetime


class SafetyGuardrails(BaseModel):
    """Explicit exposure of AI/response safety settings."""

    autonomous_response_enabled: bool
    simulation_mode: bool


class ModuleStatus(BaseModel):
    """Real implementation state of a platform module."""

    key: str
    name: str
    phase: str
    status: Literal["active", "configured", "not_configured", "planned"]
    details: str


class IntegrationSummary(BaseModel):
    """Configuration state without exposing secrets."""

    name: str
    category: str
    enabled: bool
    configured: bool
    status: Literal["active", "configured", "not_configured", "disabled", "planned"]


class PlatformMetrics(BaseModel):
    """Live database counts — strictly zero when no data has been ingested."""

    security_events: int = Field(ge=0)
    real_events: int = Field(ge=0, default=0)
    synthetic_events: int = Field(ge=0, default=0)
    active_agents: int = Field(ge=0, default=0)
    active_alerts: int = Field(ge=0)
    alerts_critical: int = Field(ge=0, default=0)
    alerts_high: int = Field(ge=0, default=0)
    alerts_medium: int = Field(ge=0, default=0)
    alerts_low: int = Field(ge=0, default=0)
    open_incidents: int = Field(ge=0)
    critical_incidents: int = Field(ge=0)
    iocs_indexed: int = Field(ge=0)
    rag_documents: int = Field(ge=0)


class SystemStatusResponse(BaseModel):
    """Aggregated Phase 1 platform status with zero fabricated telemetry."""

    app_name: str
    app_full_title: str
    version: str
    environment: str
    current_phase: str
    database_connected: bool
    database_error: str | None = None
    safety: SafetyGuardrails
    metrics: PlatformMetrics
    modules: list[ModuleStatus]
    integrations: list[IntegrationSummary]
    ai_experiment_status: Literal["pending", "running", "completed", "no_active_comparison"]
    timestamp_utc: datetime
