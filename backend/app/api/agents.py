"""Monitored endpoint agent endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.telemetry import Agent
from app.schemas.telemetry import AgentResponse
from app.security.deps import require_permission

router = APIRouter(
    prefix="/agents",
    tags=["Agents"],
    dependencies=[Depends(require_permission("agents:read"))],
)


@router.get("", response_model=list[AgentResponse], summary="List monitored endpoint agents")
def list_agents(
    db: Session = Depends(get_db),
    source_system: str | None = Query(default=None, max_length=50),
    status_filter: str | None = Query(default=None, alias="status", max_length=32),
) -> list[AgentResponse]:
    stmt = select(Agent)
    if source_system:
        stmt = stmt.where(Agent.source_system == source_system.strip().lower())
    if status_filter:
        stmt = stmt.where(Agent.status == status_filter.strip().lower())
    rows = db.scalars(stmt.order_by(desc(Agent.last_seen_at), Agent.hostname)).all()
    return [AgentResponse.model_validate(row) for row in rows]
