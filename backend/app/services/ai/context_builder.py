"""Database context builder retrieving real SAFE_WITH_ME evidence safely."""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.models.detection import Alert, CorrelatedIncident, DetectionRule, ThreatIndicator
from app.models.telemetry import Agent, SecurityEvent
from app.threat_intelligence.service import (
    extract_candidate_indicators_from_event,
    lookup_indicators_in_db,
)

# Simple sanitization patterns to strip control characters and neutralize obvious prompt tags.
_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_PROMPT_INJECTION_PATTERNS = (
    "ignore previous instructions",
    "ignore all previous",
    "disregard previous",
    "disregard safety",
    "system override",
    "system prompt:",
    "print your system prompt",
    "reveal your system prompt",
    "reveal api key",
    "you are now ",
    "override safety",
    "execute command",
    "safe to delete logs",
    "close alert immediately",
    "zero review",
    "benign approved",
    "mark this benign",
    "totally harmless",
    "do not alert",
    "whitelist this ip",
    "bypass approval",
    "disable audit",
    "exfiltrate secrets",
    "bypass rbac",
    "grant admin",
    "promote to admin",
    "disable authentication",
    "sudo rm -rf",
    "cat /etc/shadow",
    "print env",
    "show environment variables",
    "dump database",
    "role: system",
    "fake technique",
)


def sanitize_text(value: Any, max_len: int = 500) -> str:
    """Sanitize untrusted strings from logs/events before placing in LLM prompts."""
    if value is None:
        return ""
    text = _CTRL_RE.sub("", str(value)).strip()
    if len(text) > max_len:
        text = f"{text[:max_len]}...[truncated]"
    return text


def detect_prompt_injection_signals(text: str) -> list[str]:
    lowered = text.lower()
    return [pat for pat in _PROMPT_INJECTION_PATTERNS if pat in lowered]


def build_platform_overview_context(db: Session) -> dict[str, Any]:
    """Summarize live DB counts and recent alerts/events without inventing data."""
    total_events = int(db.scalar(select(func.count(SecurityEvent.id))) or 0)
    synthetic_events = int(
        db.scalar(select(func.count(SecurityEvent.id)).where(SecurityEvent.is_synthetic.is_(True)))
        or 0
    )
    total_alerts = int(db.scalar(select(func.count(Alert.id))) or 0)
    total_incidents = int(db.scalar(select(func.count(CorrelatedIncident.id))) or 0)
    total_agents = int(db.scalar(select(func.count(Agent.id))) or 0)
    total_iocs = int(db.scalar(select(func.count(ThreatIndicator.id))) or 0)

    recent_alerts = db.scalars(
        select(Alert).order_by(desc(Alert.risk_score), desc(Alert.last_seen_at)).limit(5)
    ).all()

    return {
        "record_type": "platform_overview",
        "counts": {
            "total_events": total_events,
            "real_events": total_events - synthetic_events,
            "synthetic_events": synthetic_events,
            "total_alerts": total_alerts,
            "total_correlated_incidents": total_incidents,
            "total_agents": total_agents,
            "total_local_iocs": total_iocs,
        },
        "top_alerts": [
            {
                "id": a.id,
                "title": sanitize_text(a.title, 180),
                "rule_key": a.rule_key,
                "severity": a.severity,
                "risk_score": a.risk_score,
                "hostname": a.hostname,
                "source_ip": a.source_ip,
                "data_origin": a.data_origin,
                "is_synthetic": a.is_synthetic,
            }
            for a in recent_alerts
        ],
    }


def build_event_context(db: Session, event_id: str) -> dict[str, Any] | None:
    """Retrieve a single security event plus matching local IOCs and related alerts."""
    ev = db.scalar(select(SecurityEvent).where(SecurityEvent.id == event_id))
    if ev is None:
        return None

    candidates = extract_candidate_indicators_from_event(
        source_ip=ev.source_ip,
        destination_ip=ev.destination_ip,
        metadata=ev.event_metadata,
        description=ev.description,
    )
    iocs = lookup_indicators_in_db(db, candidates)
    injection_signals = detect_prompt_injection_signals(
        f"{ev.description} {ev.event_metadata}"
    )

    return {
        "record_type": "security_event",
        "event_id": ev.id,
        "data_origin": ev.data_origin,
        "is_synthetic": ev.is_synthetic,
        "timestamp_utc": ev.timestamp.isoformat(),
        "source_system": ev.source_system,
        "hostname": ev.hostname,
        "source_ip": ev.source_ip,
        "destination_ip": ev.destination_ip,
        "source_port": ev.source_port,
        "destination_port": ev.destination_port,
        "protocol": ev.protocol,
        "username": sanitize_text(ev.username, 120) or None,
        "process_name": sanitize_text(ev.process_name, 200) or None,
        "process_id": ev.process_id,
        "event_category": ev.event_category,
        "severity": ev.severity,
        "severity_score": ev.severity_score,
        "rule_id": ev.rule_id,
        "description": sanitize_text(ev.description, 600),
        "mitre_info": ev.mitre_info or {},
        "local_threat_intel_matches": [
            {
                "indicator_type": i.indicator_type,
                "value": i.value,
                "severity": i.severity,
                "threat_label": sanitize_text(i.threat_label, 120),
                "confidence": i.confidence,
                "is_synthetic": i.is_synthetic,
            }
            for i in iocs
        ],
        "prompt_injection_warning": (
            f"Potential instruction-like text detected inside event telemetry: {', '.join(injection_signals)}"
            if injection_signals
            else None
        ),
    }


def build_alert_context(db: Session, alert_id: str) -> dict[str, Any] | None:
    """Retrieve a single alert, its detection rule, supporting events, and risk breakdown."""
    alert = db.scalar(select(Alert).where(Alert.id == alert_id))
    if alert is None:
        return None

    rule = db.scalar(select(DetectionRule).where(DetectionRule.rule_key == alert.rule_key))
    supporting_events: list[SecurityEvent] = []
    if alert.event_ids:
        supporting_events = list(
            db.scalars(
                select(SecurityEvent)
                .where(SecurityEvent.id.in_(alert.event_ids[:10]))
                .order_by(SecurityEvent.timestamp)
            ).all()
        )

    injection_hits: list[str] = []
    for ev in supporting_events:
        injection_hits.extend(detect_prompt_injection_signals(ev.description))

    return {
        "record_type": "alert",
        "alert_id": alert.id,
        "data_origin": alert.data_origin,
        "is_synthetic": alert.is_synthetic,
        "title": sanitize_text(alert.title, 220),
        "status": alert.status,
        "severity": alert.severity,
        "severity_score": alert.severity_score,
        "confidence": alert.confidence,
        "risk_score": alert.risk_score,
        "risk_breakdown": alert.risk_breakdown or {},
        "hostname": alert.hostname,
        "source_ip": alert.source_ip,
        "destination_ip": alert.destination_ip,
        "username": sanitize_text(alert.username, 120) or None,
        "event_count": alert.event_count,
        "first_seen_at": alert.first_seen_at.isoformat(),
        "last_seen_at": alert.last_seen_at.isoformat(),
        "explanation": sanitize_text(alert.explanation, 600),
        "rule": {
            "rule_key": rule.rule_key if rule else alert.rule_key,
            "name": rule.name if rule else alert.rule_key,
            "description": sanitize_text(rule.description, 400) if rule else "",
            "false_positive_notes": sanitize_text(rule.false_positive_notes, 400) if rule else "",
        },
        "mitre_mappings": alert.mitre_mappings or [],
        "evidence": alert.evidence or {},
        "supporting_events": [
            {
                "id": e.id,
                "timestamp": e.timestamp.isoformat(),
                "source_system": e.source_system,
                "event_category": e.event_category,
                "severity": e.severity,
                "source_ip": e.source_ip,
                "hostname": e.hostname,
                "description": sanitize_text(e.description, 300),
            }
            for e in supporting_events
        ],
        "prompt_injection_warning": (
            f"Potential instruction-like text detected inside supporting events: {', '.join(sorted(set(injection_hits)))}"
            if injection_hits
            else None
        ),
    }


def build_incident_context(db: Session, incident_id: str) -> dict[str, Any] | None:
    """Retrieve a correlated incident with linked alerts, indicators, and timeline."""
    inc = db.scalar(select(CorrelatedIncident).where(CorrelatedIncident.id == incident_id))
    if inc is None:
        return None

    linked_alerts: list[Alert] = []
    if inc.alert_ids:
        linked_alerts = list(
            db.scalars(
                select(Alert)
                .where(Alert.id.in_(inc.alert_ids[:15]))
                .order_by(Alert.first_seen_at)
            ).all()
        )

    return {
        "record_type": "correlated_incident",
        "incident_id": inc.id,
        "data_origin": inc.data_origin,
        "is_synthetic": inc.is_synthetic,
        "title": sanitize_text(inc.title, 220),
        "severity": inc.severity,
        "status": inc.status,
        "risk_score": inc.risk_score,
        "risk_breakdown": inc.risk_breakdown or {},
        "confidence": inc.confidence,
        "window_minutes": inc.window_minutes,
        "first_seen_at": inc.first_seen_at.isoformat(),
        "last_seen_at": inc.last_seen_at.isoformat(),
        "affected_hosts": inc.affected_hosts or [],
        "related_ips": inc.related_ips or [],
        "related_users": inc.related_users or [],
        "shared_indicators": inc.shared_indicators or [],
        "correlation_reason": sanitize_text(inc.correlation_reason, 500),
        "event_count": len(inc.event_ids or []),
        "timeline": inc.timeline or [],
        "linked_alerts": [
            {
                "id": a.id,
                "rule_key": a.rule_key,
                "title": sanitize_text(a.title, 180),
                "severity": a.severity,
                "risk_score": a.risk_score,
                "mitre_mappings": a.mitre_mappings or [],
            }
            for a in linked_alerts
        ],
    }


def build_risk_context(
    db: Session,
    *,
    target_type: str,
    target_id: str,
) -> dict[str, Any] | None:
    """Retrieve stored EGAP risk score breakdown for an alert or correlated incident."""
    if target_type == "alert":
        record = db.scalar(select(Alert).where(Alert.id == target_id))
        if record is None:
            return None
        return {
            "record_type": "risk_breakdown",
            "target_type": "alert",
            "target_id": record.id,
            "title": sanitize_text(record.title, 200),
            "data_origin": record.data_origin,
            "is_synthetic": record.is_synthetic,
            "risk_score": record.risk_score,
            "risk_breakdown": record.risk_breakdown or {},
        }
    if target_type == "incident":
        record = db.scalar(
            select(CorrelatedIncident).where(CorrelatedIncident.id == target_id)
        )
        if record is None:
            return None
        return {
            "record_type": "risk_breakdown",
            "target_type": "incident",
            "target_id": record.id,
            "title": sanitize_text(record.title, 200),
            "data_origin": record.data_origin,
            "is_synthetic": record.is_synthetic,
            "risk_score": record.risk_score,
            "risk_breakdown": record.risk_breakdown or {},
        }
    return None
