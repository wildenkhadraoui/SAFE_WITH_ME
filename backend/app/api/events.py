"""Events Explorer and multi-source event ingestion API endpoints."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.integrations.linux import parse_linux_logs
from app.integrations.service import ingest_normalized_events
from app.integrations.suricata import parse_suricata_eve
from app.integrations.wazuh import map_wazuh_alert_to_event
from app.integrations.windows import parse_windows_events
from app.models.telemetry import SecurityEvent
from app.schemas.telemetry import (
    DataOrigin,
    EventStatsResponse,
    IngestionResult,
    NormalizedIngestRequest,
    PaginatedEventsResponse,
    RawPayloadIngestRequest,
    SecurityEventDetail,
    SecurityEventSummary,
    SeverityLevel,
)
from app.security.deps import require_permission

router = APIRouter(
    prefix="/events",
    tags=["Events"],
    dependencies=[Depends(require_permission("events:read"))],
)


@router.get("", response_model=PaginatedEventsResponse, summary="Query normalized security events")
def list_events(
    db: Session = Depends(get_db),
    q: str | None = Query(default=None, max_length=200, description="Search description, host, IP, user, rule"),
    source_system: str | None = Query(default=None, max_length=50),
    hostname: str | None = Query(default=None, max_length=255),
    severity: SeverityLevel | None = Query(default=None),
    event_category: str | None = Query(default=None, max_length=80),
    source_ip: str | None = Query(default=None, max_length=64),
    destination_ip: str | None = Query(default=None, max_length=64),
    data_origin: DataOrigin | None = Query(default=None),
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
    sort_by: Literal["timestamp", "severity_score", "ingested_at", "source_system"] = Query(
        default="timestamp"
    ),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
) -> PaginatedEventsResponse:
    """List persisted security events with filtering, search, sorting, and pagination."""
    stmt = select(SecurityEvent)
    count_stmt = select(func.count(SecurityEvent.id))

    filters = []
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        filters.append(
            or_(
                SecurityEvent.description.ilike(pattern),
                SecurityEvent.hostname.ilike(pattern),
                SecurityEvent.source_ip.ilike(pattern),
                SecurityEvent.destination_ip.ilike(pattern),
                SecurityEvent.username.ilike(pattern),
                SecurityEvent.process_name.ilike(pattern),
                SecurityEvent.rule_id.ilike(pattern),
            )
        )
    if source_system:
        filters.append(SecurityEvent.source_system == source_system.strip().lower())
    if hostname:
        filters.append(SecurityEvent.hostname.ilike(f"%{hostname.strip().lower()}%"))
    if severity:
        filters.append(SecurityEvent.severity == severity)
    if event_category:
        filters.append(SecurityEvent.event_category == event_category.strip().lower())
    if source_ip:
        filters.append(SecurityEvent.source_ip == source_ip.strip())
    if destination_ip:
        filters.append(SecurityEvent.destination_ip == destination_ip.strip())
    if data_origin:
        filters.append(SecurityEvent.data_origin == data_origin)
    if start_time:
        filters.append(SecurityEvent.timestamp >= start_time)
    if end_time:
        filters.append(SecurityEvent.timestamp <= end_time)

    if filters:
        stmt = stmt.where(*filters)
        count_stmt = count_stmt.where(*filters)

    total = int(db.scalar(count_stmt) or 0)
    sort_col = getattr(SecurityEvent, sort_by)
    order_expr = asc(sort_col) if sort_order == "asc" else desc(sort_col)

    rows = db.scalars(
        stmt.order_by(order_expr, desc(SecurityEvent.id))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return PaginatedEventsResponse(
        items=[SecurityEventSummary.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total > 0 else 0,
    )


@router.get("/stats", response_model=EventStatsResponse, summary="Aggregated telemetry counts")
def get_event_stats(db: Session = Depends(get_db)) -> EventStatsResponse:
    """Return real DB event counts grouped by origin, severity, source, and category."""
    total = int(db.scalar(select(func.count(SecurityEvent.id))) or 0)

    origin_rows = db.execute(
        select(SecurityEvent.data_origin, func.count(SecurityEvent.id)).group_by(
            SecurityEvent.data_origin
        )
    ).all()
    origin_counts = {str(origin): int(count) for origin, count in origin_rows}

    sev_rows = db.execute(
        select(SecurityEvent.severity, func.count(SecurityEvent.id)).group_by(
            SecurityEvent.severity
        )
    ).all()
    src_rows = db.execute(
        select(SecurityEvent.source_system, func.count(SecurityEvent.id)).group_by(
            SecurityEvent.source_system
        )
    ).all()
    cat_rows = db.execute(
        select(SecurityEvent.event_category, func.count(SecurityEvent.id)).group_by(
            SecurityEvent.event_category
        )
    ).all()

    return EventStatsResponse(
        total_events=total,
        real_events=origin_counts.get("real", 0),
        synthetic_events=origin_counts.get("synthetic", 0),
        lab_demo_events=origin_counts.get("lab_demo", 0),
        by_severity={str(k): int(v) for k, v in sev_rows},
        by_source={str(k): int(v) for k, v in src_rows},
        by_category={str(k): int(v) for k, v in cat_rows},
    )


@router.get("/{event_id}", response_model=SecurityEventDetail, summary="Event detail with raw log")
def get_event_detail(event_id: str, db: Session = Depends(get_db)) -> SecurityEventDetail:
    """Return full normalized event and preserved original raw evidence."""
    event = db.scalar(select(SecurityEvent).where(SecurityEvent.id == event_id))
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Security event not found.",
        )
    return SecurityEventDetail.model_validate(event)


@router.post(
    "/ingest",
    response_model=IngestionResult,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("events:ingest"))],
    summary="Ingest already-normalized JSON events",
)
def ingest_normalized(
    request: NormalizedIngestRequest,
    db: Session = Depends(get_db),
) -> IngestionResult:
    source = request.events[0].source_system if request.events else "custom"
    return ingest_normalized_events(
        db,
        request.events,
        source_system=source,
        data_origin=request.data_origin,
    )


@router.post(
    "/ingest/suricata",
    response_model=IngestionResult,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("events:ingest"))],
    summary="Parse and ingest Suricata EVE JSON/NDJSON",
)
def ingest_suricata(
    request: RawPayloadIngestRequest,
    db: Session = Depends(get_db),
) -> IngestionResult:
    events, errors = parse_suricata_eve(
        request.payload,
        default_hostname=request.default_hostname,
        data_origin=request.data_origin,
    )
    return ingest_normalized_events(
        db,
        events,
        source_system="suricata",
        data_origin=request.data_origin,
        parse_errors=errors,
    )


@router.post(
    "/ingest/windows",
    response_model=IngestionResult,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("events:ingest"))],
    summary="Parse and ingest Windows Sysmon or Security Event Logs",
)
def ingest_windows(
    request: RawPayloadIngestRequest,
    db: Session = Depends(get_db),
) -> IngestionResult:
    events, errors = parse_windows_events(
        request.payload,
        default_hostname=request.default_hostname,
        data_origin=request.data_origin,
    )
    return ingest_normalized_events(
        db,
        events,
        source_system="windows",
        data_origin=request.data_origin,
        parse_errors=errors,
    )


@router.post(
    "/ingest/linux",
    response_model=IngestionResult,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("events:ingest"))],
    summary="Parse and ingest Linux auth.log / syslog records",
)
def ingest_linux(
    request: RawPayloadIngestRequest,
    db: Session = Depends(get_db),
) -> IngestionResult:
    events, errors = parse_linux_logs(
        request.payload,
        default_hostname=request.default_hostname,
        data_origin=request.data_origin,
    )
    return ingest_normalized_events(
        db,
        events,
        source_system="linux",
        data_origin=request.data_origin,
        parse_errors=errors,
    )


@router.post(
    "/ingest/wazuh",
    response_model=IngestionResult,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("events:ingest"))],
    summary="Normalize and ingest exported Wazuh alert JSON records",
)
def ingest_wazuh_alerts(
    request: RawPayloadIngestRequest,
    db: Session = Depends(get_db),
) -> IngestionResult:
    import json

    raw = request.payload
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            return IngestionResult(
                source_system="wazuh",
                data_origin=request.data_origin,
                received=1,
                ingested=0,
                duplicates_skipped=0,
                rejected=1,
                errors=[f"Invalid JSON: {exc}"],
            )
        records = [parsed] if isinstance(parsed, dict) else parsed
    elif isinstance(raw, dict):
        records = [raw]
    else:
        records = raw

    events = []
    errors = []
    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            errors.append(f"Record {idx}: expected JSON object")
            continue
        try:
            events.append(map_wazuh_alert_to_event(rec, data_origin=request.data_origin))
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Record {idx}: {exc}")

    return ingest_normalized_events(
        db,
        events,
        source_system="wazuh",
        data_origin=request.data_origin,
        parse_errors=errors,
    )
