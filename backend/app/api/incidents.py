"""Phase 10 SOC Incident Management, Collaboration Timeline & Controlled Response Simulation API."""

from __future__ import annotations

import csv
import io
import json
import math
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.api.ai import get_ai_service
from app.database.session import get_db
from app.datasets.taxonomy import sanitize_csv_cell
from app.models.auth import User
from app.models.detection import Alert, CorrelatedIncident
from app.models.foundation import AuditLog
from app.models.incidents import IncidentActivity, IncidentCase, ResponseAction
from app.security.deps import require_permission
from app.services.ai.ai_service import AIService

router = APIRouter(
    prefix="/incidents",
    tags=["SOC Incidents & Response Simulation"],
    dependencies=[Depends(require_permission("incidents:read"))],
)

IncidentStatus = Literal["new", "open", "investigating", "contained", "resolved", "closed"]
Severity = Literal["info", "low", "medium", "high", "critical"]
SimulatedActionType = Literal[
    "isolate_account",
    "contain_host",
    "block_ip",
    "preserve_evidence",
    "escalate",
]

SIMULATED_OUTCOMES: dict[str, str] = {
    "isolate_account": "SIMULATED: Account session quarantine ticket queued. No real identity directory was modified.",
    "contain_host": "SIMULATED: Endpoint network-isolation policy staged. No host firewall or EDR action was executed.",
    "block_ip": "SIMULATED: Perimeter blocklist entry drafted for human firewall review. No traffic was blocked.",
    "preserve_evidence": "SIMULATED: Forensic snapshot request recorded in audit trail. No disk/memory acquisition executed.",
    "escalate": "SIMULATED: Tier-2 SOC escalation notification logged. No external paging system was triggered.",
}


class IncidentCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=240)
    description: str = Field(default="", max_length=4000)
    category: str = Field(default="intrusion", max_length=80)
    severity: Severity = "medium"
    owner_username: str | None = Field(default=None, max_length=64)
    alert_ids: list[str] = Field(default_factory=list)
    event_ids: list[str] = Field(default_factory=list)
    mitre_technique_ids: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    data_origin: Literal["operational", "synthetic", "public_benchmark"] = "operational"


class IncidentUpdateRequest(BaseModel):
    status: IncidentStatus | None = None
    severity: Severity | None = None
    category: str | None = Field(default=None, max_length=80)
    owner_username: str | None = Field(default=None, max_length=64)
    resolution_notes: str | None = Field(default=None, max_length=4000)
    tags: list[str] | None = None


class NoteCreateRequest(BaseModel):
    activity_type: Literal["note", "comment"] = "note"
    content: str = Field(..., min_length=1, max_length=3000)


class EvidenceCreateRequest(BaseModel):
    label: str = Field(..., min_length=2, max_length=160)
    value: str = Field(..., min_length=1, max_length=1000)
    source: str = Field(default="analyst", max_length=120)


class ResponseActionRequest(BaseModel):
    action_type: SimulatedActionType
    target: str = Field(..., min_length=1, max_length=255)
    reason: str = Field(default="", max_length=1000)


class ResponseActionDecisionRequest(BaseModel):
    decision: Literal["approve", "reject"]
    note: str = Field(default="", max_length=500)


class ActivityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    incident_id: str
    activity_type: str
    source_type: str
    actor: str
    summary: str
    details: dict[str, Any]
    created_at: datetime


class ResponseActionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    incident_id: str
    action_type: str
    target: str
    reason: str
    status: str
    is_simulated: bool
    execution_mode: str
    requested_by: str
    approved_by: str | None = None
    approved_at: datetime | None = None
    simulated_result: str
    created_at: datetime


class IncidentSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    description: str
    category: str
    severity: str
    status: str
    owner_username: str | None = None
    created_by: str
    correlated_incident_id: str | None = None
    alert_ids: list[str]
    event_ids: list[str]
    mitre_technique_ids: list[str]
    tags: list[str]
    data_origin: str
    closed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class IncidentDetailResponse(IncidentSummaryResponse):
    evidence_items: list[dict[str, Any]]
    ai_summary: dict[str, Any] | None = None
    resolution_notes: str
    activities: list[ActivityResponse] = Field(default_factory=list)
    response_actions: list[ResponseActionResponse] = Field(default_factory=list)


def _get_case_or_404(db: Session, incident_id: str) -> IncidentCase:
    case = db.scalar(select(IncidentCase).where(IncidentCase.id == incident_id))
    if case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident case not found.")
    return case


def _serialize_detail(db: Session, case: IncidentCase) -> IncidentDetailResponse:
    acts = db.scalars(
        select(IncidentActivity)
        .where(IncidentActivity.incident_id == case.id)
        .order_by(IncidentActivity.created_at)
    ).all()
    actions = db.scalars(
        select(ResponseAction)
        .where(ResponseAction.incident_id == case.id)
        .order_by(desc(ResponseAction.created_at))
    ).all()
    base = IncidentSummaryResponse.model_validate(case).model_dump()
    return IncidentDetailResponse(
        **base,
        evidence_items=case.evidence_items or [],
        ai_summary=case.ai_summary,
        resolution_notes=case.resolution_notes,
        activities=[ActivityResponse.model_validate(a) for a in acts],
        response_actions=[ResponseActionResponse.model_validate(r) for r in actions],
    )


@router.get("", summary="List managed SOC incident cases with filtering and pagination")
def list_incidents(
    q: str | None = Query(default=None, max_length=200),
    status_filter: str | None = Query(default=None, alias="status", max_length=32),
    severity: str | None = Query(default=None, max_length=16),
    owner: str | None = Query(default=None, max_length=64),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    stmt = select(IncidentCase)
    if q and q.strip():
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                IncidentCase.title.ilike(pat),
                IncidentCase.description.ilike(pat),
                IncidentCase.category.ilike(pat),
            )
        )
    if status_filter:
        stmt = stmt.where(IncidentCase.status == status_filter.strip().lower())
    if severity:
        stmt = stmt.where(IncidentCase.severity == severity.strip().lower())
    if owner:
        stmt = stmt.where(IncidentCase.owner_username == owner.strip().lower())

    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    rows = db.scalars(
        stmt.order_by(desc(IncidentCase.updated_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": [IncidentSummaryResponse.model_validate(r).model_dump(mode="json") for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, math.ceil(total / page_size)) if total > 0 else 0,
    }


@router.post("", response_model=IncidentDetailResponse, status_code=status.HTTP_201_CREATED, summary="Create a manual SOC incident case")
def create_incident(
    payload: IncidentCreateRequest,
    user: User = Depends(require_permission("incidents:manage")),
    db: Session = Depends(get_db),
) -> IncidentDetailResponse:
    case = IncidentCase(
        title=payload.title.strip(),
        description=payload.description.strip(),
        category=payload.category.strip().lower(),
        severity=payload.severity,
        status="new",
        owner_username=payload.owner_username.strip().lower() if payload.owner_username else user.username,
        created_by=user.username,
        alert_ids=list(dict.fromkeys(payload.alert_ids)),
        event_ids=list(dict.fromkeys(payload.event_ids)),
        mitre_technique_ids=list(dict.fromkeys(payload.mitre_technique_ids)),
        tags=[t.strip() for t in payload.tags if t.strip()][:20],
        data_origin=payload.data_origin,
    )
    db.add(case)
    db.flush()
    db.add(
        IncidentActivity(
            incident_id=case.id,
            activity_type="system_event",
            source_type="system",
            actor=user.username,
            summary=f"Incident case created (severity={case.severity}, owner={case.owner_username}).",
        )
    )
    db.add(
        AuditLog(
            actor=user.username,
            action="incident.create",
            resource_type="incident_case",
            resource_id=case.id,
            outcome="success",
            details=f"severity={case.severity} category={case.category}",
        )
    )
    db.commit()
    db.refresh(case)
    return _serialize_detail(db, case)


@router.post(
    "/from-correlation/{correlated_id}",
    response_model=IncidentDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Promote a correlated incident into a managed SOC incident case",
)
def create_from_correlation(
    correlated_id: str,
    user: User = Depends(require_permission("incidents:manage")),
    db: Session = Depends(get_db),
) -> IncidentDetailResponse:
    corr = db.scalar(select(CorrelatedIncident).where(CorrelatedIncident.id == correlated_id))
    if corr is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Correlated incident not found.")

    mitre_ids: list[str] = []
    if corr.alert_ids:
        for alert in db.scalars(select(Alert).where(Alert.id.in_(corr.alert_ids))).all():
            for m in (alert.mitre_mappings or []):
                tid = str(m.get("technique_id") or "").strip()
                if tid and tid not in mitre_ids:
                    mitre_ids.append(tid)

    case = IncidentCase(
        title=corr.title,
        description=corr.correlation_reason,
        category="correlated_intrusion",
        severity=corr.severity,
        status="open",
        owner_username=user.username,
        created_by=user.username,
        correlated_incident_id=corr.id,
        alert_ids=list(corr.alert_ids or []),
        event_ids=list(corr.event_ids or []),
        mitre_technique_ids=mitre_ids,
        tags=["promoted_from_correlation"],
        data_origin="synthetic" if corr.is_synthetic else "operational",
    )
    db.add(case)
    db.flush()
    db.add(
        IncidentActivity(
            incident_id=case.id,
            activity_type="system_event",
            source_type="system",
            actor="correlation_engine",
            summary=f"Promoted from correlated incident {corr.id[:8]} ({len(case.alert_ids)} alerts, risk={corr.risk_score}).",
            details={"correlated_incident_id": corr.id, "risk_score": corr.risk_score},
        )
    )
    db.add(
        AuditLog(
            actor=user.username,
            action="incident.promote",
            resource_type="incident_case",
            resource_id=case.id,
            outcome="success",
            details=f"correlated_id={corr.id}",
        )
    )
    db.commit()
    db.refresh(case)
    return _serialize_detail(db, case)


@router.get("/{incident_id}", response_model=IncidentDetailResponse, summary="Incident detail with timeline and simulated actions")
def get_incident(incident_id: str, db: Session = Depends(get_db)) -> IncidentDetailResponse:
    return _serialize_detail(db, _get_case_or_404(db, incident_id))


@router.patch("/{incident_id}", response_model=IncidentDetailResponse, summary="Update incident status, severity, owner, tags, or resolution")
def update_incident(
    incident_id: str,
    payload: IncidentUpdateRequest,
    user: User = Depends(require_permission("incidents:manage")),
    db: Session = Depends(get_db),
) -> IncidentDetailResponse:
    case = _get_case_or_404(db, incident_id)
    changes: list[str] = []

    if payload.status is not None and payload.status != case.status:
        prev = case.status
        case.status = payload.status
        if payload.status == "closed":
            case.closed_at = datetime.now(UTC)
        elif prev == "closed":
            case.closed_at = None
        changes.append(f"status:{prev}->{payload.status}")
        db.add(
            IncidentActivity(
                incident_id=case.id,
                activity_type="status_change",
                source_type="analyst",
                actor=user.username,
                summary=f"Status changed from '{prev}' to '{payload.status}'.",
                details={"from": prev, "to": payload.status},
            )
        )

    if payload.owner_username is not None:
        new_owner = payload.owner_username.strip().lower() or None
        if new_owner != case.owner_username:
            prev_owner = case.owner_username
            case.owner_username = new_owner
            changes.append(f"owner:{prev_owner}->{new_owner}")
            db.add(
                IncidentActivity(
                    incident_id=case.id,
                    activity_type="assignment",
                    source_type="analyst",
                    actor=user.username,
                    summary=f"Owner changed from '{prev_owner or 'unassigned'}' to '{new_owner or 'unassigned'}'.",
                )
            )

    if payload.severity is not None and payload.severity != case.severity:
        changes.append(f"severity:{case.severity}->{payload.severity}")
        case.severity = payload.severity
    if payload.category is not None:
        case.category = payload.category.strip().lower()
    if payload.resolution_notes is not None:
        case.resolution_notes = payload.resolution_notes.strip()
        changes.append("resolution_notes_updated")
    if payload.tags is not None:
        case.tags = [t.strip() for t in payload.tags if t.strip()][:20]

    db.add(
        AuditLog(
            actor=user.username,
            action="incident.update",
            resource_type="incident_case",
            resource_id=case.id,
            outcome="success",
            details=", ".join(changes) or "no_op",
        )
    )
    db.commit()
    db.refresh(case)
    return _serialize_detail(db, case)


@router.post("/{incident_id}/notes", response_model=IncidentDetailResponse, summary="Add analyst note or collaboration comment")
def add_note(
    incident_id: str,
    payload: NoteCreateRequest,
    user: User = Depends(require_permission("incidents:manage")),
    db: Session = Depends(get_db),
) -> IncidentDetailResponse:
    case = _get_case_or_404(db, incident_id)
    db.add(
        IncidentActivity(
            incident_id=case.id,
            activity_type=payload.activity_type,
            source_type="analyst",
            actor=user.username,
            summary=payload.content.strip(),
        )
    )
    db.add(
        AuditLog(
            actor=user.username,
            action=f"incident.{payload.activity_type}",
            resource_type="incident_case",
            resource_id=case.id,
            outcome="success",
        )
    )
    db.commit()
    return _serialize_detail(db, case)


@router.post("/{incident_id}/evidence", response_model=IncidentDetailResponse, summary="Attach observed evidence item to an incident")
def add_evidence(
    incident_id: str,
    payload: EvidenceCreateRequest,
    user: User = Depends(require_permission("incidents:manage")),
    db: Session = Depends(get_db),
) -> IncidentDetailResponse:
    case = _get_case_or_404(db, incident_id)
    item = {
        "label": payload.label.strip(),
        "value": payload.value.strip(),
        "source": payload.source.strip(),
        "added_by": user.username,
        "added_at": datetime.now(UTC).isoformat(),
    }
    case.evidence_items = [*(case.evidence_items or []), item]
    db.add(
        IncidentActivity(
            incident_id=case.id,
            activity_type="evidence",
            source_type="analyst",
            actor=user.username,
            summary=f"Attached evidence: {item['label']} = {item['value'][:120]}",
            details=item,
        )
    )
    db.add(
        AuditLog(
            actor=user.username,
            action="incident.evidence_add",
            resource_type="incident_case",
            resource_id=case.id,
            outcome="success",
            details=f"label={item['label']}",
        )
    )
    db.commit()
    return _serialize_detail(db, case)


@router.post("/{incident_id}/ai-summarize", response_model=IncidentDetailResponse, summary="Attach advisory local AI investigation summary")
def ai_summarize_case(
    incident_id: str,
    user: User = Depends(require_permission("ai:use")),
    db: Session = Depends(get_db),
    ai_service: AIService = Depends(get_ai_service),
) -> IncidentDetailResponse:
    case = _get_case_or_404(db, incident_id)
    if case.correlated_incident_id:
        res = ai_service.summarize_incident(
            db, incident_id=case.correlated_incident_id, actor=user.username
        )
    else:
        prompt = (
            f"Summarize this SOC incident case strictly from the provided fields: "
            f"title={case.title}, severity={case.severity}, status={case.status}, "
            f"category={case.category}, mitre={case.mitre_technique_ids}, "
            f"evidence_count={len(case.evidence_items or [])}. "
            f"Identify missing evidence and suggest human-reviewed investigation questions."
        )
        res = ai_service.chat(db, message=prompt, include_platform_context=False, actor=user.username)

    case.ai_summary = res
    db.add(
        IncidentActivity(
            incident_id=case.id,
            activity_type="ai_analysis",
            source_type="ai",
            actor=res.get("model_name") or "qwen2.5:1.5b",
            summary=f"Advisory AI summary attached (fallback={res.get('fallback_used')}, human_review_required=true).",
            details={"fallback_used": res.get("fallback_used"), "latency_ms": res.get("latency_ms")},
        )
    )
    db.commit()
    return _serialize_detail(db, case)


@router.post(
    "/{incident_id}/response-actions",
    response_model=ResponseActionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Request a strictly SIMULATED, non-destructive response action (requires approval)",
)
def request_simulated_action(
    incident_id: str,
    payload: ResponseActionRequest,
    user: User = Depends(require_permission("incidents:manage")),
    db: Session = Depends(get_db),
) -> ResponseActionResponse:
    case = _get_case_or_404(db, incident_id)
    action = ResponseAction(
        incident_id=case.id,
        action_type=payload.action_type,
        target=payload.target.strip(),
        reason=payload.reason.strip(),
        status="pending_approval",
        is_simulated=True,
        execution_mode="SIMULATED",
        requested_by=user.username,
        simulated_result="Awaiting explicit human analyst authorization (no action executed).",
    )
    db.add(action)
    db.flush()
    db.add(
        IncidentActivity(
            incident_id=case.id,
            activity_type="response_simulation",
            source_type="analyst",
            actor=user.username,
            summary=f"[SIMULATED] Requested '{action.action_type}' on '{action.target}' (pending approval).",
            details={"action_id": action.id, "is_simulated": True},
        )
    )
    db.add(
        AuditLog(
            actor=user.username,
            action="response_sim.request",
            resource_type="response_action",
            resource_id=action.id,
            outcome="success",
            details=f"incident={case.id} type={action.action_type} SIMULATED",
        )
    )
    db.commit()
    db.refresh(action)
    return ResponseActionResponse.model_validate(action)


@router.post(
    "/{incident_id}/response-actions/{action_id}/decision",
    response_model=ResponseActionResponse,
    summary="Approve or reject a SIMULATED response action (zero real OS/network execution)",
)
def decide_simulated_action(
    incident_id: str,
    action_id: str,
    payload: ResponseActionDecisionRequest,
    user: User = Depends(require_permission("incidents:manage")),
    db: Session = Depends(get_db),
) -> ResponseActionResponse:
    case = _get_case_or_404(db, incident_id)
    action = db.scalar(
        select(ResponseAction).where(
            ResponseAction.id == action_id, ResponseAction.incident_id == case.id
        )
    )
    if action is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Response action not found.")
    if action.status != "pending_approval":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Action already finalized ({action.status}).",
        )

    now = datetime.now(UTC)
    action.approved_by = user.username
    action.approved_at = now
    action.is_simulated = True
    action.execution_mode = "SIMULATED"
    if payload.decision == "approve":
        action.status = "approved_simulated"
        action.simulated_result = SIMULATED_OUTCOMES[action.action_type]
    else:
        action.status = "rejected"
        action.simulated_result = f"REJECTED by {user.username}. {payload.note}".strip()

    db.add(
        IncidentActivity(
            incident_id=case.id,
            activity_type="response_simulation",
            source_type="analyst",
            actor=user.username,
            summary=f"[SIMULATED] {action.action_type} on '{action.target}' -> {action.status}.",
            details={"action_id": action.id, "decision": payload.decision, "is_simulated": True},
        )
    )
    db.add(
        AuditLog(
            actor=user.username,
            action=f"response_sim.{payload.decision}",
            resource_type="response_action",
            resource_id=action.id,
            outcome="success",
            details=f"incident={case.id} type={action.action_type} status={action.status} SIMULATED",
        )
    )
    db.commit()
    db.refresh(action)
    return ResponseActionResponse.model_validate(action)


@router.get("/{incident_id}/export", summary="Export sanitized incident investigation report (JSON or CSV)")
def export_incident_report(
    incident_id: str,
    export_format: Literal["json", "csv"] = Query(default="json", alias="format"),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    detail = _serialize_detail(db, _get_case_or_404(db, incident_id))
    if export_format == "json":
        buf = io.BytesIO(json.dumps(detail.model_dump(mode="json"), indent=2).encode("utf-8"))
        return StreamingResponse(
            buf,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="incident_{incident_id[:8]}.json"'},
        )
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["timestamp", "source_type", "activity_type", "actor", "summary"])
    for a in detail.activities:
        w.writerow(
            [
                sanitize_csv_cell(a.created_at.isoformat()),
                sanitize_csv_cell(a.source_type),
                sanitize_csv_cell(a.activity_type),
                sanitize_csv_cell(a.actor),
                sanitize_csv_cell(a.summary),
            ]
        )
    buf = io.BytesIO(out.getvalue().encode("utf-8"))
    return StreamingResponse(
        buf,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="incident_{incident_id[:8]}.csv"'},
    )
