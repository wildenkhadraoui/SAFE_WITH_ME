"""Pydantic schemas for Phase 3 detection, alerts, correlation, risk, MITRE, and threat intel."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

IndicatorType = Literal["ip", "domain", "url", "hash"]
AlertStatus = Literal["open", "investigating", "resolved", "false_positive"]


class DetectionRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    rule_key: str
    name: str
    description: str
    enabled: bool
    severity: str
    category: str
    required_fields: list[str]
    conditions: dict[str, Any]
    mitre_technique_ids: list[str]
    false_positive_notes: str
    confidence: float
    created_at: datetime
    updated_at: datetime


class DetectionRuleUpdateRequest(BaseModel):
    enabled: bool | None = None
    severity: Literal["info", "low", "medium", "high", "critical"] | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    conditions: dict[str, Any] | None = None


class RunDetectionRequest(BaseModel):
    data_origin: Literal["real", "synthetic", "lab_demo"] | None = None
    rule_keys: list[str] | None = None


class RunDetectionResponse(BaseModel):
    rules_evaluated: int
    events_scanned: int
    alerts_created: int
    duplicates_skipped: int
    alert_ids: list[str]


class AlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    alert_hash: str
    rule_id: str | None
    rule_key: str
    title: str
    description: str
    explanation: str
    severity: str
    severity_score: int
    confidence: float
    status: str
    hostname: str | None
    source_ip: str | None
    destination_ip: str | None
    username: str | None
    event_count: int
    first_seen_at: datetime
    last_seen_at: datetime
    mitre_mappings: list[dict[str, Any]]
    evidence: dict[str, Any]
    event_ids: list[str]
    risk_score: float
    risk_breakdown: dict[str, Any]
    data_origin: str
    is_synthetic: bool


class PaginatedAlertsResponse(BaseModel):
    items: list[AlertResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class AlertStatusUpdateRequest(BaseModel):
    status: AlertStatus


class RunCorrelationRequest(BaseModel):
    window_minutes: int = Field(default=30, ge=1, le=1440)
    data_origin: Literal["real", "synthetic", "lab_demo"] | None = None


class RunCorrelationResponse(BaseModel):
    alerts_analyzed: int
    incidents_created: int
    duplicates_skipped: int
    window_minutes: int


class CorrelatedIncidentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    correlation_hash: str
    title: str
    severity: str
    risk_score: float
    risk_breakdown: dict[str, Any]
    confidence: float
    status: str
    affected_hosts: list[str]
    related_ips: list[str]
    related_users: list[str]
    alert_ids: list[str]
    event_ids: list[str]
    timeline: list[dict[str, Any]]
    shared_indicators: list[str]
    correlation_reason: str
    window_minutes: int
    first_seen_at: datetime
    last_seen_at: datetime
    data_origin: str
    is_synthetic: bool


class PaginatedCorrelatedResponse(BaseModel):
    items: list[CorrelatedIncidentResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class RiskCalculationRequest(BaseModel):
    severity: Literal["info", "low", "medium", "high", "critical"] = "medium"
    severity_score: float | None = Field(default=None, ge=0.0, le=100.0)
    event_count: int = Field(default=1, ge=1, le=100000)
    confidence: float = Field(default=0.75, ge=0.0, le=1.0)
    correlated_alert_count: int = Field(default=1, ge=1, le=1000)
    shared_indicator_count: int = Field(default=0, ge=0, le=1000)
    threat_intel_hits: int = Field(default=0, ge=0, le=1000)
    threat_intel_max_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    asset_criticality: float | None = Field(default=None, ge=0.0, le=100.0)


class ThreatIndicatorCreateRequest(BaseModel):
    indicator_type: IndicatorType
    value: str = Field(min_length=1, max_length=512)
    severity: Literal["info", "low", "medium", "high", "critical"] = "medium"
    confidence: float = Field(default=0.75, ge=0.0, le=1.0)
    threat_label: str = Field(min_length=1, max_length=160)
    source: str = Field(default="local_ioc_db", max_length=120)
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    is_synthetic: bool = False


class ThreatIndicatorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    indicator_type: str
    value: str
    severity: str
    confidence: float
    threat_label: str
    source: str
    description: str
    tags: list[str]
    is_synthetic: bool
    enrichment_cache: dict[str, Any]
    first_seen_at: datetime
    last_seen_at: datetime


class PaginatedIndicatorsResponse(BaseModel):
    items: list[ThreatIndicatorResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class MitreTechniqueSummary(BaseModel):
    technique_id: str
    name: str
    tactic: str
    description: str
    url: str
    data_source: str
    mapped_rules: list[str]
    alert_count: int
    sample_evidence: list[str]
