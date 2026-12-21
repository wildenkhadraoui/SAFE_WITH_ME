"""Detection rules, engine execution, alerts, correlation, and risk analysis APIs."""

from __future__ import annotations

import math
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.detection.engine import run_detection_engine, seed_default_rules
from app.models.detection import Alert, DetectionRule
from app.models.foundation import AuditLog
from app.schemas.detection import (
    AlertResponse,
    AlertStatusUpdateRequest,
    DetectionRuleResponse,
    DetectionRuleUpdateRequest,
    PaginatedAlertsResponse,
    RunDetectionRequest,
    RunDetectionResponse,
)
from app.security.deps import require_permission

router = APIRouter(
    tags=["Detection & Alerts"],
    dependencies=[Depends(require_permission("alerts:read"))],
)


@router.get("/detection-rules", response_model=list[DetectionRuleResponse], summary="List detection rules")
def list_detection_rules(
    db: Session = Depends(get_db),
    enabled: bool | None = Query(default=None),
    severity: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=150),
) -> list[DetectionRuleResponse]:
    seed_default_rules(db)
    stmt = select(DetectionRule)
    if enabled is not None:
        stmt = stmt.where(DetectionRule.enabled.is_(enabled))
    if severity:
        stmt = stmt.where(DetectionRule.severity == severity.strip().lower())
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                DetectionRule.rule_key.ilike(pattern),
                DetectionRule.name.ilike(pattern),
                DetectionRule.description.ilike(pattern),
                DetectionRule.category.ilike(pattern),
            )
        )
    rows = db.scalars(stmt.order_by(DetectionRule.rule_key)).all()
    return [DetectionRuleResponse.model_validate(r) for r in rows]


@router.patch(
    "/detection-rules/{rule_key}",
    response_model=DetectionRuleResponse,
    summary="Enable/disable or tune a detection rule",
)
def update_detection_rule(
    rule_key: str,
    payload: DetectionRuleUpdateRequest,
    db: Session = Depends(get_db),
    actor=Depends(require_permission("rules:manage")),
) -> DetectionRuleResponse:
    seed_default_rules(db)
    rule = db.scalar(select(DetectionRule).where(DetectionRule.rule_key == rule_key))
    if rule is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Detection rule not found.")
    if payload.enabled is not None:
        rule.enabled = payload.enabled
    if payload.severity is not None:
        rule.severity = payload.severity
    if payload.confidence is not None:
        rule.confidence = payload.confidence
    if payload.conditions is not None:
        rule.conditions = {**(rule.conditions or {}), **payload.conditions}
    db.add(
        AuditLog(
            actor=actor.username,
            action="rule.update",
            resource_type="detection_rule",
            resource_id=rule_key,
            outcome="success",
            details=f"enabled={rule.enabled} severity={rule.severity} confidence={rule.confidence}",
        )
    )
    db.commit()
    db.refresh(rule)
    return DetectionRuleResponse.model_validate(rule)


@router.post(
    "/detection/run",
    response_model=RunDetectionResponse,
    dependencies=[Depends(require_permission("rules:manage"))],
    summary="Execute detection engine",
)
def trigger_detection_run(
    request: RunDetectionRequest | None = None,
    db: Session = Depends(get_db),
) -> RunDetectionResponse:
    req = request or RunDetectionRequest()
    result = run_detection_engine(
        db,
        data_origin=req.data_origin,
        rule_keys=req.rule_keys,
    )
    return RunDetectionResponse(**result)


@router.get("/alerts", response_model=PaginatedAlertsResponse, summary="Query generated security alerts")
def list_alerts(
    db: Session = Depends(get_db),
    q: str | None = Query(default=None, max_length=200),
    severity: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    rule_key: str | None = Query(default=None),
    data_origin: str | None = Query(default=None),
    sort_by: Literal["last_seen_at", "risk_score", "severity_score", "event_count"] = Query(
        default="risk_score"
    ),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
) -> PaginatedAlertsResponse:
    stmt = select(Alert)
    count_stmt = select(func.count(Alert.id))
    filters = []
    if q and q.strip():
        pat = f"%{q.strip()}%"
        filters.append(
            or_(
                Alert.title.ilike(pat),
                Alert.explanation.ilike(pat),
                Alert.hostname.ilike(pat),
                Alert.source_ip.ilike(pat),
                Alert.rule_key.ilike(pat),
                Alert.username.ilike(pat),
            )
        )
    if severity:
        filters.append(Alert.severity == severity.strip().lower())
    if status_filter:
        filters.append(Alert.status == status_filter.strip().lower())
    if rule_key:
        filters.append(Alert.rule_key == rule_key.strip())
    if data_origin:
        filters.append(Alert.data_origin == data_origin.strip().lower())

    if filters:
        stmt = stmt.where(*filters)
        count_stmt = count_stmt.where(*filters)

    total = int(db.scalar(count_stmt) or 0)
    col = getattr(Alert, sort_by)
    order_expr = asc(col) if sort_order == "asc" else desc(col)
    rows = db.scalars(
        stmt.order_by(order_expr, desc(Alert.last_seen_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return PaginatedAlertsResponse(
        items=[AlertResponse.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total > 0 else 0,
    )


@router.get("/alerts/{alert_id}", response_model=AlertResponse, summary="Alert detail and risk breakdown")
def get_alert(alert_id: str, db: Session = Depends(get_db)) -> AlertResponse:
    alert = db.scalar(select(Alert).where(Alert.id == alert_id))
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    return AlertResponse.model_validate(alert)


@router.patch("/alerts/{alert_id}/status", response_model=AlertResponse, summary="Update alert status")
def update_alert_status(
    alert_id: str,
    payload: AlertStatusUpdateRequest,
    db: Session = Depends(get_db),
    actor=Depends(require_permission("alerts:investigate")),
) -> AlertResponse:
    alert = db.scalar(select(Alert).where(Alert.id == alert_id))
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    prev = alert.status
    alert.status = payload.status
    db.add(
        AuditLog(
            actor=actor.username,
            action="alert.status_update",
            resource_type="alert",
            resource_id=alert.id,
            outcome="success",
            details=f"{prev}->{payload.status}",
        )
    )
    db.commit()
    db.refresh(alert)
    return AlertResponse.model_validate(alert)


@router.post("/alerts/bulk-status", summary="Bulk update alert triage status with audit logging")
def bulk_update_alert_status(
    payload: dict,
    db: Session = Depends(get_db),
    actor=Depends(require_permission("alerts:investigate")),
) -> dict:
    alert_ids = payload.get("alert_ids")
    new_status = str(payload.get("status") or "").strip().lower()
    if not isinstance(alert_ids, list) or not alert_ids:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="alert_ids must be a non-empty list.",
        )
    if new_status not in {"open", "investigating", "resolved", "false_positive"}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid alert status.",
        )
    rows = db.scalars(select(Alert).where(Alert.id.in_([str(i) for i in alert_ids[:100]]))).all()
    for a in rows:
        prev = a.status
        a.status = new_status
        db.add(
            AuditLog(
                actor=actor.username,
                action="alert.bulk_status_update",
                resource_type="alert",
                resource_id=a.id,
                outcome="success",
                details=f"{prev}->{new_status}",
            )
        )
    db.commit()
    return {"updated": len(rows), "status": new_status}
