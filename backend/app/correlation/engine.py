"""Explainable alert & event correlation engine using Union-Find clustering."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.detection import Alert, CorrelatedIncident
from app.models.foundation import AuditLog
from app.services.risk_scoring import SEVERITY_BASE_SCORE, compute_risk_score

SEVERITY_RANK = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}


def _utc(dt: datetime) -> datetime:
    return dt.astimezone(UTC) if dt.tzinfo else dt.replace(tzinfo=UTC)


def _shared_link_reasons(a: Alert, b: Alert, window: timedelta) -> list[str]:
    """Return human-readable reasons linking two alerts within the time window."""
    # Check temporal proximity.
    if _utc(a.last_seen_at) < _utc(b.first_seen_at) - window:
        return []
    if _utc(b.last_seen_at) < _utc(a.first_seen_at) - window:
        return []

    reasons: list[str] = []
    if a.source_ip and b.source_ip and a.source_ip == b.source_ip:
        reasons.append(f"shared source IP {a.source_ip}")
    if a.destination_ip and b.destination_ip and a.destination_ip == b.destination_ip:
        reasons.append(f"shared destination IP {a.destination_ip}")
    if a.hostname and b.hostname and a.hostname.lower() == b.hostname.lower():
        reasons.append(f"shared host {a.hostname}")
    if a.username and b.username and a.username.lower() == b.username.lower():
        reasons.append(f"shared user {a.username}")
    return reasons


def run_correlation_engine(
    db: Session,
    *,
    window_minutes: int = 30,
    data_origin: str | None = None,
    actor: str = "correlation_engine",
) -> dict[str, Any]:
    """Group related alerts within a configurable time window and explain every cluster."""
    window = timedelta(minutes=max(1, window_minutes))
    stmt = select(Alert)
    if data_origin:
        stmt = stmt.where(Alert.data_origin == data_origin)
    alerts = list(db.scalars(stmt.order_by(Alert.first_seen_at)).all())

    if not alerts:
        return {
            "alerts_analyzed": 0,
            "incidents_created": 0,
            "duplicates_skipped": 0,
            "window_minutes": window_minutes,
        }

    # Disjoint-set (Union-Find) clustering preserving link reasons.
    parent = list(range(len(alerts)))
    cluster_reasons: dict[int, set[str]] = {i: set() for i in range(len(alerts))}

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x: int, y: int, reasons: list[str]) -> None:
        rx, ry = find(x), find(y)
        if rx == ry:
            cluster_reasons[rx].update(reasons)
            return
        parent[ry] = rx
        cluster_reasons[rx].update(cluster_reasons[ry])
        cluster_reasons[rx].update(reasons)

    for i in range(len(alerts)):
        for j in range(i + 1, len(alerts)):
            # Do not mix real and synthetic alerts in the same correlated incident.
            if alerts[i].is_synthetic != alerts[j].is_synthetic:
                continue
            reasons = _shared_link_reasons(alerts[i], alerts[j], window)
            if reasons:
                union(i, j, reasons)

    groups: dict[int, list[Alert]] = {}
    for idx, alert in enumerate(alerts):
        root = find(idx)
        groups.setdefault(root, []).append(alert)

    incidents_created = 0
    duplicates_skipped = 0

    for root, group_alerts in groups.items():
        group_alerts.sort(key=lambda a: _utc(a.first_seen_at))
        alert_ids = sorted(a.id for a in group_alerts)
        corr_hash = hashlib.sha256(
            json.dumps(
                {"alert_ids": alert_ids, "window_minutes": window_minutes},
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()

        existing = db.scalar(
            select(CorrelatedIncident).where(CorrelatedIncident.correlation_hash == corr_hash)
        )
        if existing is not None:
            duplicates_skipped += 1
            continue

        hosts = sorted({a.hostname for a in group_alerts if a.hostname})
        ips = sorted(
            {ip for a in group_alerts for ip in (a.source_ip, a.destination_ip) if ip}
        )
        users = sorted({a.username for a in group_alerts if a.username})
        event_ids = sorted({eid for a in group_alerts for eid in (a.event_ids or [])})
        reasons_list = sorted(cluster_reasons.get(root, set()))
        shared_indicators = sorted({r.split(" ", 2)[-1] for r in reasons_list}) if reasons_list else []

        top_alert = max(group_alerts, key=lambda a: SEVERITY_RANK.get(a.severity, 0))
        max_sev = top_alert.severity
        max_sev_score = max(a.severity_score for a in group_alerts)
        ti_hits = sum(
            int((a.risk_breakdown or {}).get("threat_intel_hits", 0)) for a in group_alerts
        )
        total_events = sum(a.event_count for a in group_alerts)
        avg_conf = sum(a.confidence for a in group_alerts) / len(group_alerts)

        risk_score, risk_breakdown = compute_risk_score(
            severity=max_sev,
            severity_score=max(max_sev_score, SEVERITY_BASE_SCORE.get(max_sev, 10.0)),
            event_count=total_events,
            confidence=avg_conf,
            correlated_alert_count=len(group_alerts),
            shared_indicator_count=len(shared_indicators),
            threat_intel_hits=ti_hits,
            threat_intel_max_confidence=0.8 if ti_hits > 0 else 0.0,
        )

        if len(group_alerts) == 1:
            reason_text = (
                f"Single isolated alert ({group_alerts[0].rule_key}) with no other alerts "
                f"sharing host, IP, or user within the {window_minutes}-minute correlation window."
            )
            title = group_alerts[0].title
        else:
            joined = ", ".join(reasons_list) if reasons_list else "temporal proximity"
            reason_text = (
                f"Grouped {len(group_alerts)} alerts within {window_minutes}m window via: {joined}."
            )
            anchor = ips[0] if ips else (hosts[0] if hosts else "multi-asset")
            title = f"Correlated Activity ({len(group_alerts)} alerts) — {anchor}"

        timeline = [
            {
                "timestamp": _utc(a.first_seen_at).isoformat(),
                "alert_id": a.id,
                "rule_key": a.rule_key,
                "title": a.title,
                "severity": a.severity,
                "hostname": a.hostname,
                "source_ip": a.source_ip,
            }
            for a in group_alerts
        ]

        is_synthetic = any(a.is_synthetic for a in group_alerts)
        origin = "synthetic" if is_synthetic else "real"

        db.add(
            CorrelatedIncident(
                correlation_hash=corr_hash,
                title=title[:240],
                severity=max_sev,
                risk_score=risk_score,
                risk_breakdown=risk_breakdown,
                confidence=round(avg_conf, 3),
                status="open",
                affected_hosts=hosts,
                related_ips=ips,
                related_users=users,
                alert_ids=alert_ids,
                event_ids=event_ids,
                timeline=timeline,
                shared_indicators=shared_indicators,
                correlation_reason=reason_text,
                window_minutes=window_minutes,
                first_seen_at=_utc(group_alerts[0].first_seen_at),
                last_seen_at=_utc(max(a.last_seen_at for a in group_alerts)),
                data_origin=origin,
                is_synthetic=is_synthetic,
            )
        )
        incidents_created += 1

    db.add(
        AuditLog(
            actor=actor,
            action="correlation.run",
            resource_type="correlated_incidents",
            outcome="success",
            details=(
                f"alerts_analyzed={len(alerts)} window_minutes={window_minutes} "
                f"incidents_created={incidents_created} duplicates_skipped={duplicates_skipped}"
            ),
        )
    )
    db.commit()

    return {
        "alerts_analyzed": len(alerts),
        "incidents_created": incidents_created,
        "duplicates_skipped": duplicates_skipped,
        "window_minutes": window_minutes,
    }
