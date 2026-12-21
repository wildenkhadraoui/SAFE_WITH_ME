"""Pydantic schemas for normalized security events, agents, and ingestion."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SeverityLevel = Literal["info", "low", "medium", "high", "critical"]
DataOrigin = Literal["real", "synthetic", "lab_demo"]


class NormalizedEventInput(BaseModel):
    """Canonical normalized security event schema accepted by ingestion."""

    timestamp: datetime
    source_system: str = Field(min_length=1, max_length=50)
    hostname: str | None = Field(default=None, max_length=255)
    source_ip: str | None = Field(default=None, max_length=64)
    destination_ip: str | None = Field(default=None, max_length=64)
    source_port: int | None = Field(default=None, ge=0, le=65535)
    destination_port: int | None = Field(default=None, ge=0, le=65535)
    protocol: str | None = Field(default=None, max_length=32)
    username: str | None = Field(default=None, max_length=150)
    process_name: str | None = Field(default=None, max_length=255)
    process_id: int | None = Field(default=None, ge=0)
    event_category: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1)
    severity: SeverityLevel = "info"
    severity_score: int = Field(default=0, ge=0, le=100)
    rule_id: str | None = Field(default=None, max_length=100)
    mitre_info: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    raw_event: dict[str, Any] = Field(default_factory=dict)
    data_origin: DataOrigin = "real"
    is_synthetic: bool = False

    @field_validator("source_system", "event_category")
    @classmethod
    def normalize_lower(cls, value: str) -> str:
        return value.strip().lower()


class SecurityEventSummary(BaseModel):
    """List representation of a persisted security event."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    event_hash: str
    agent_id: str | None
    timestamp: datetime
    ingested_at: datetime
    source_system: str
    hostname: str | None
    source_ip: str | None
    destination_ip: str | None
    source_port: int | None
    destination_port: int | None
    protocol: str | None
    username: str | None
    process_name: str | None
    process_id: int | None
    event_category: str
    description: str
    severity: str
    severity_score: int
    rule_id: str | None
    mitre_info: dict[str, Any]
    event_metadata: dict[str, Any]
    data_origin: str
    is_synthetic: bool


class SecurityEventDetail(SecurityEventSummary):
    """Detailed event representation including preserved raw evidence."""

    raw_event: dict[str, Any]


class PaginatedEventsResponse(BaseModel):
    """Paginated Events Explorer response."""

    items: list[SecurityEventSummary]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total_pages: int = Field(ge=0)


class EventStatsResponse(BaseModel):
    """Real database aggregation for Events Explorer dashboards."""

    total_events: int = Field(ge=0)
    real_events: int = Field(ge=0)
    synthetic_events: int = Field(ge=0)
    lab_demo_events: int = Field(ge=0)
    by_severity: dict[str, int]
    by_source: dict[str, int]
    by_category: dict[str, int]


class IngestionResult(BaseModel):
    """Summary returned after ingesting a batch of events."""

    source_system: str
    data_origin: DataOrigin
    received: int = Field(ge=0)
    ingested: int = Field(ge=0)
    duplicates_skipped: int = Field(ge=0)
    rejected: int = Field(ge=0)
    errors: list[str] = Field(default_factory=list)
    event_ids: list[str] = Field(default_factory=list)


class NormalizedIngestRequest(BaseModel):
    events: list[NormalizedEventInput] = Field(min_length=1, max_length=500)
    data_origin: DataOrigin = "real"


class RawPayloadIngestRequest(BaseModel):
    """Ingest raw JSON objects or NDJSON/syslog text lines through a parser."""

    payload: list[dict[str, Any]] | dict[str, Any] | str
    default_hostname: str | None = None
    data_origin: DataOrigin = "real"


class AgentResponse(BaseModel):
    """Persisted endpoint agent summary."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    external_id: str | None
    name: str
    hostname: str
    ip_address: str | None
    os_name: str | None
    os_version: str | None
    source_system: str
    status: str
    last_seen_at: datetime | None
    is_synthetic: bool
    agent_metadata: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class WazuhCheckResponse(BaseModel):
    """Result of checking live Wazuh API connectivity."""

    configured: bool
    enabled: bool
    reachable: bool
    status: Literal["connected", "not_configured", "disabled", "error"]
    message: str
    api_version: str | None = None
    agents_count: int | None = None
