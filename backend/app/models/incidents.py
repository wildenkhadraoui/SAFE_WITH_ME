"""ORM models for Phase 10 SOC Incident Management, Collaboration Timeline & Simulated Response."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, utc_now


class IncidentCase(Base, TimestampMixin):
    """Managed SOC incident lifecycle record (manual or promoted from correlated incident)."""

    __tablename__ = "incident_cases"
    __table_args__ = (
        Index("ix_incident_cases_status_severity", "status", "severity"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title: Mapped[str] = mapped_column(String(240), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    category: Mapped[str] = mapped_column(String(80), nullable=False, default="intrusion", index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium", index=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="new", index=True
    )  # new | open | investigating | contained | resolved | closed
    owner_username: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    created_by: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    correlated_incident_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("correlated_incidents.id", ondelete="SET NULL"), nullable=True, index=True
    )
    alert_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    event_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    mitre_technique_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    evidence_items: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    ai_summary: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    resolution_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    data_origin: Mapped[str] = mapped_column(String(24), nullable=False, default="operational", index=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    activities: Mapped[list[IncidentActivity]] = relationship(
        back_populates="incident", cascade="all, delete-orphan"
    )
    response_actions: Mapped[list[ResponseAction]] = relationship(
        back_populates="incident", cascade="all, delete-orphan"
    )


class IncidentActivity(Base):
    """Chronological timeline entry distinguishing automated system events from analyst actions."""

    __tablename__ = "incident_activities"
    __table_args__ = (
        Index("ix_incident_activities_inc_time", "incident_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    incident_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("incident_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    activity_type: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )  # note | comment | evidence | status_change | assignment | ai_analysis | response_simulation | system_event
    source_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="analyst"
    )  # analyst | system | ai
    actor: Mapped[str] = mapped_column(String(80), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    incident: Mapped[IncidentCase] = relationship(back_populates="activities")


class ResponseAction(Base, TimestampMixin):
    """Strictly simulated, non-destructive incident response action requiring analyst approval."""

    __tablename__ = "response_actions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    incident_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("incident_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    action_type: Mapped[str] = mapped_column(
        String(40), nullable=False
    )  # isolate_account | contain_host | block_ip | preserve_evidence | escalate
    target: Mapped[str] = mapped_column(String(255), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending_approval", index=True
    )  # pending_approval | approved_simulated | rejected
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    execution_mode: Mapped[str] = mapped_column(String(24), default="SIMULATED", nullable=False)
    requested_by: Mapped[str] = mapped_column(String(80), nullable=False)
    approved_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    simulated_result: Mapped[str] = mapped_column(Text, nullable=False, default="")

    incident: Mapped[IncidentCase] = relationship(back_populates="response_actions")
