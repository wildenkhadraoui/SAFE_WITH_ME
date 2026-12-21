"""Correlation, Risk Scoring Analysis, MITRE ATT&CK, and Threat Intelligence APIs."""

from __future__ import annotations

import math
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.correlation.engine import run_correlation_engine
from app.database.session import get_db
from app.detection.engine import seed_default_rules
from app.models.detection import Alert, CorrelatedIncident, DetectionRule, MitreTechnique, ThreatIndicator
from app.models.foundation import AuditLog
from app.schemas.detection import (
    CorrelatedIncidentResponse,
    MitreTechniqueSummary,
    PaginatedCorrelatedResponse,
    PaginatedIndicatorsResponse,
    RiskCalculationRequest,
    RunCorrelationRequest,
    RunCorrelationResponse,
    ThreatIndicatorCreateRequest,
    ThreatIndicatorResponse,
)
from app.security.deps import require_permission
from app.services.risk_scoring import DEFAULT_WEIGHTS, compute_risk_score
from app.threat_intelligence.service import (
    build_external_enrichment_status,
    get_provider_statuses,
    lookup_indicators_in_db,
    normalize_indicator_value,
)

router = APIRouter(
    tags=["Correlation, Risk, MITRE & Threat Intel"],
    dependencies=[Depends(require_permission("threat_intel:read"))],
)


@router.post(
    "/correlation/run",
    response_model=RunCorrelationResponse,
    dependencies=[Depends(require_permission("incidents:manage"))],
    summary="Run alert correlation",
)
def trigger_correlation_run(
    request: RunCorrelationRequest | None = None,
    db: Session = Depends(get_db),
) -> RunCorrelationResponse:
    req = request or RunCorrelationRequest()
    result = run_correlation_engine(
        db,
        window_minutes=req.window_minutes,
        data_origin=req.data_origin,
    )
    return RunCorrelationResponse(**result)


@router.get("/correlation", response_model=PaginatedCorrelatedResponse, summary="List correlated incidents")
def list_correlated_incidents(
    db: Session = Depends(get_db),
    q: str | None = Query(default=None, max_length=200),
    severity: str | None = Query(default=None),
    data_origin: str | None = Query(default=None),
    sort_by: Literal["risk_score", "last_seen_at", "first_seen_at"] = Query(default="risk_score"),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
) -> PaginatedCorrelatedResponse:
    stmt = select(CorrelatedIncident)
    count_stmt = select(func.count(CorrelatedIncident.id))
    filters = []
    if q and q.strip():
        pat = f"%{q.strip()}%"
        filters.append(
            or_(
                CorrelatedIncident.title.ilike(pat),
                CorrelatedIncident.correlation_reason.ilike(pat),
            )
        )
    if severity:
        filters.append(CorrelatedIncident.severity == severity.strip().lower())
    if data_origin:
        filters.append(CorrelatedIncident.data_origin == data_origin.strip().lower())
    if filters:
        stmt = stmt.where(*filters)
        count_stmt = count_stmt.where(*filters)

    total = int(db.scalar(count_stmt) or 0)
    col = getattr(CorrelatedIncident, sort_by)
    order_expr = asc(col) if sort_order == "asc" else desc(col)
    rows = db.scalars(
        stmt.order_by(order_expr, desc(CorrelatedIncident.last_seen_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return PaginatedCorrelatedResponse(
        items=[CorrelatedIncidentResponse.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total > 0 else 0,
    )


@router.get("/risk/summary", summary="Aggregated risk distribution and formula metadata")
def get_risk_summary(db: Session = Depends(get_db)) -> dict[str, Any]:
    alerts = list(db.scalars(select(Alert)).all())
    incidents = list(db.scalars(select(CorrelatedIncident)).all())

    buckets = {"low": 0, "medium": 0, "high": 0, "critical": 0}
    for a in alerts:
        tier = str((a.risk_breakdown or {}).get("risk_tier", "low"))
        if tier in buckets:
            buckets[tier] += 1

    avg_alert_risk = round(sum(a.risk_score for a in alerts) / len(alerts), 2) if alerts else 0.0
    max_alert_risk = round(max((a.risk_score for a in alerts), default=0.0), 2)
    avg_incident_risk = (
        round(sum(i.risk_score for i in incidents) / len(incidents), 2) if incidents else 0.0
    )

    top_alerts = sorted(alerts, key=lambda a: a.risk_score, reverse=True)[:10]

    return {
        "formula": "R = 0.30*S + 0.25*C + 0.20*T + 0.15*A + 0.10*F + repetition_bonus (0-100)",
        "weights": DEFAULT_WEIGHTS,
        "experimental_notice": (
            "Weights are initial experimental values (EGAP model) pending empirical calibration."
        ),
        "total_alerts_scored": len(alerts),
        "total_correlated_scored": len(incidents),
        "avg_alert_risk": avg_alert_risk,
        "max_alert_risk": max_alert_risk,
        "avg_incident_risk": avg_incident_risk,
        "distribution": buckets,
        "top_risk_alerts": [
            {
                "id": a.id,
                "title": a.title,
                "severity": a.severity,
                "risk_score": a.risk_score,
                "risk_breakdown": a.risk_breakdown,
                "is_synthetic": a.is_synthetic,
            }
            for a in top_alerts
        ],
    }


@router.post("/risk/calculate", summary="Interactive explainable risk score calculator")
def calculate_risk(request: RiskCalculationRequest) -> dict[str, Any]:
    score, breakdown = compute_risk_score(**request.model_dump())
    return {"risk_score": score, "breakdown": breakdown}


@router.get("/mitre/techniques", response_model=list[MitreTechniqueSummary], summary="MITRE ATT&CK mappings")
def list_mitre_techniques(
    db: Session = Depends(get_db),
    tactic: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=150),
) -> list[MitreTechniqueSummary]:
    seed_default_rules(db)
    tech_stmt = select(MitreTechnique)
    if tactic:
        tech_stmt = tech_stmt.where(MitreTechnique.tactic.ilike(f"%{tactic.strip()}%"))
    if q and q.strip():
        pat = f"%{q.strip()}%"
        tech_stmt = tech_stmt.where(
            or_(
                MitreTechnique.technique_id.ilike(pat),
                MitreTechnique.name.ilike(pat),
                MitreTechnique.description.ilike(pat),
            )
        )
    techniques = list(db.scalars(tech_stmt.order_by(MitreTechnique.technique_id)).all())
    rules = list(db.scalars(select(DetectionRule)).all())
    alerts = list(db.scalars(select(Alert)).all())

    results: list[MitreTechniqueSummary] = []
    for tech in techniques:
        mapped_rules = [
            r.rule_key for r in rules if tech.technique_id in (r.mitre_technique_ids or [])
        ]
        matching_alerts = [
            a
            for a in alerts
            if any(
                m.get("technique_id") == tech.technique_id
                for m in (a.mitre_mappings or [])
                if isinstance(m, dict)
            )
        ]
        sample_ev = [a.explanation for a in matching_alerts[:3]]
        results.append(
            MitreTechniqueSummary(
                technique_id=tech.technique_id,
                name=tech.name,
                tactic=tech.tactic,
                description=tech.description,
                url=tech.url,
                data_source=tech.data_source,
                mapped_rules=mapped_rules,
                alert_count=len(matching_alerts),
                sample_evidence=sample_ev,
            )
        )
    return results


@router.get("/threat-intel/providers", summary="Optional Threat Intelligence provider statuses")
def threat_intel_providers() -> list[dict[str, Any]]:
    return get_provider_statuses()


@router.get(
    "/threat-intel/indicators",
    response_model=PaginatedIndicatorsResponse,
    summary="List local threat indicators (IOCs)",
)
def list_indicators(
    db: Session = Depends(get_db),
    q: str | None = Query(default=None, max_length=200),
    indicator_type: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
) -> PaginatedIndicatorsResponse:
    stmt = select(ThreatIndicator)
    count_stmt = select(func.count(ThreatIndicator.id))
    filters = []
    if q and q.strip():
        pat = f"%{q.strip()}%"
        filters.append(
            or_(
                ThreatIndicator.value.ilike(pat),
                ThreatIndicator.threat_label.ilike(pat),
                ThreatIndicator.source.ilike(pat),
            )
        )
    if indicator_type:
        filters.append(ThreatIndicator.indicator_type == indicator_type.strip().lower())
    if severity:
        filters.append(ThreatIndicator.severity == severity.strip().lower())
    if filters:
        stmt = stmt.where(*filters)
        count_stmt = count_stmt.where(*filters)

    total = int(db.scalar(count_stmt) or 0)
    rows = db.scalars(
        stmt.order_by(desc(ThreatIndicator.last_seen_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return PaginatedIndicatorsResponse(
        items=[ThreatIndicatorResponse.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total > 0 else 0,
    )


@router.post(
    "/threat-intel/indicators",
    response_model=ThreatIndicatorResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a validated indicator to the local IOC database",
)
def create_indicator(
    payload: ThreatIndicatorCreateRequest,
    db: Session = Depends(get_db),
    actor=Depends(require_permission("threat_intel:manage")),
) -> ThreatIndicatorResponse:
    try:
        normalized = normalize_indicator_value(payload.indicator_type, payload.value)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

    existing = db.scalar(
        select(ThreatIndicator).where(
            ThreatIndicator.indicator_type == payload.indicator_type,
            ThreatIndicator.value == normalized,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Indicator already exists in local IOC database.",
        )

    ioc = ThreatIndicator(
        indicator_type=payload.indicator_type,
        value=normalized,
        severity=payload.severity,
        confidence=payload.confidence,
        threat_label=payload.threat_label,
        source=payload.source,
        description=payload.description,
        tags=payload.tags,
        is_synthetic=payload.is_synthetic,
    )
    db.add(ioc)
    db.flush()
    db.add(
        AuditLog(
            actor=actor.username,
            action="threat_intel.create",
            resource_type="threat_indicator",
            resource_id=ioc.id,
            outcome="success",
            details=f"type={ioc.indicator_type} severity={ioc.severity}",
        )
    )
    db.commit()
    db.refresh(ioc)
    return ThreatIndicatorResponse.model_validate(ioc)


@router.delete(
    "/threat-intel/indicators/{indicator_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a local IOC record",
)
def delete_indicator(
    indicator_id: str,
    db: Session = Depends(get_db),
    actor=Depends(require_permission("threat_intel:manage")),
) -> None:
    ioc = db.scalar(select(ThreatIndicator).where(ThreatIndicator.id == indicator_id))
    if ioc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Indicator not found.")
    db.delete(ioc)
    db.add(
        AuditLog(
            actor=actor.username,
            action="threat_intel.delete",
            resource_type="threat_indicator",
            resource_id=indicator_id,
            outcome="success",
        )
    )
    db.commit()


@router.get("/threat-intel/lookup", summary="Lookup an indicator in local IOC store")
def lookup_indicator(
    value: str = Query(min_length=1, max_length=512),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    matches = lookup_indicators_in_db(db, [value])
    return {
        "query": value,
        "matched": len(matches) > 0,
        "matches": [
            {
                **ThreatIndicatorResponse.model_validate(m).model_dump(mode="json"),
                "external_enrichment": build_external_enrichment_status(m),
            }
            for m in matches
        ],
        "providers": get_provider_statuses(),
    }
