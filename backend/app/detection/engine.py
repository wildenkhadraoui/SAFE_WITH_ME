"""Modular, configurable rule-based detection engine for SAFE_WITH_ME."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.detection.rules import DEFAULT_DETECTION_RULES
from app.models.detection import Alert, DetectionRule
from app.models.foundation import AuditLog
from app.models.telemetry import SecurityEvent
from app.services.mitre import resolve_mitre_mappings, seed_mitre_techniques
from app.services.risk_scoring import SEVERITY_BASE_SCORE, compute_risk_score
from app.threat_intelligence.service import (
    extract_candidate_indicators_from_event,
    lookup_indicators_in_db,
)


def seed_default_rules(db: Session) -> int:
    """Idempotently seed verified MITRE techniques and default detection rules."""
    seed_mitre_techniques(db)
    inserted = 0
    for item in DEFAULT_DETECTION_RULES:
        existing = db.scalar(
            select(DetectionRule).where(DetectionRule.rule_key == item["rule_key"])
        )
        if existing is None:
            db.add(DetectionRule(**item))
            inserted += 1
    if inserted:
        db.commit()
    return inserted


def _compute_alert_hash(
    *,
    rule_key: str,
    group_key: str,
    event_ids: list[str],
) -> str:
    payload = {
        "rule_key": rule_key,
        "group_key": group_key,
        "event_ids": sorted(event_ids),
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _utc(dt: datetime) -> datetime:
    return dt.astimezone(UTC) if dt.tzinfo else dt.replace(tzinfo=UTC)


def _event_matches_keywords(ev: SecurityEvent, keywords: list[str]) -> list[str]:
    if not keywords:
        return []
    haystack = " ".join(
        [
            ev.description or "",
            ev.event_category or "",
            str(ev.event_metadata or ""),
        ]
    ).lower()
    return [kw for kw in keywords if kw.lower() in haystack]


def _group_label(ev: SecurityEvent, fields: list[str]) -> str:
    parts = []
    for f in fields:
        val = getattr(ev, f, None)
        parts.append(f"{f}={val or 'unknown'}")
    return "|".join(parts)


def _upsert_alert(
    db: Session,
    *,
    rule: DetectionRule,
    events: list[SecurityEvent],
    group_key: str,
    title: str,
    explanation: str,
    evidence: dict[str, Any],
    ti_hits: int = 0,
    ti_max_conf: float = 0.0,
) -> tuple[Alert | None, bool]:
    """Create an alert if no duplicate hash exists; return (alert, created)."""
    sorted_events = sorted(events, key=lambda e: _utc(e.timestamp))
    event_ids = [e.id for e in sorted_events]
    alert_hash = _compute_alert_hash(
        rule_key=rule.rule_key, group_key=group_key, event_ids=event_ids
    )
    existing = db.scalar(select(Alert).where(Alert.alert_hash == alert_hash))
    if existing is not None:
        return existing, False

    first_ev = sorted_events[0]
    last_ev = sorted_events[-1]
    origins = {e.data_origin for e in sorted_events}
    if "real" in origins and len(origins) == 1:
        data_origin = "real"
        is_synthetic = False
    elif "synthetic" in origins:
        data_origin = "synthetic"
        is_synthetic = True
    else:
        data_origin = "lab_demo"
        is_synthetic = True

    sev_score = int(
        max(
            SEVERITY_BASE_SCORE.get(rule.severity, 10.0),
            max(e.severity_score for e in sorted_events),
        )
    )
    risk_score, risk_breakdown = compute_risk_score(
        severity=rule.severity,
        severity_score=sev_score,
        event_count=len(sorted_events),
        confidence=rule.confidence,
        correlated_alert_count=1,
        shared_indicator_count=ti_hits,
        threat_intel_hits=ti_hits,
        threat_intel_max_confidence=ti_max_conf,
    )

    mitre_mappings = resolve_mitre_mappings(
        list(rule.mitre_technique_ids or []),
        evidence_note=f"Matched rule {rule.rule_key} across {len(sorted_events)} event(s).",
        mapping_source="rule_confirmed",
    )

    alert = Alert(
        alert_hash=alert_hash,
        rule_id=rule.id,
        rule_key=rule.rule_key,
        title=title[:220],
        description=rule.description,
        explanation=explanation,
        severity=rule.severity,
        severity_score=sev_score,
        confidence=rule.confidence,
        status="open",
        hostname=first_ev.hostname,
        source_ip=next((e.source_ip for e in sorted_events if e.source_ip), None),
        destination_ip=next((e.destination_ip for e in sorted_events if e.destination_ip), None),
        username=next((e.username for e in sorted_events if e.username), None),
        event_count=len(sorted_events),
        first_seen_at=_utc(first_ev.timestamp),
        last_seen_at=_utc(last_ev.timestamp),
        mitre_mappings=mitre_mappings,
        evidence=evidence,
        event_ids=event_ids,
        risk_score=risk_score,
        risk_breakdown=risk_breakdown,
        data_origin=data_origin,
        is_synthetic=is_synthetic,
    )
    db.add(alert)
    db.flush()
    return alert, True


def run_detection_engine(
    db: Session,
    *,
    data_origin: str | None = None,
    rule_keys: list[str] | None = None,
    actor: str = "detection_engine",
) -> dict[str, Any]:
    """Evaluate enabled detection rules against persisted security events."""
    seed_default_rules(db)

    rules_stmt = select(DetectionRule).where(DetectionRule.enabled.is_(True))
    if rule_keys:
        rules_stmt = rules_stmt.where(DetectionRule.rule_key.in_(rule_keys))
    rules = list(db.scalars(rules_stmt.order_by(DetectionRule.rule_key)).all())

    ev_stmt = select(SecurityEvent)
    if data_origin:
        ev_stmt = ev_stmt.where(SecurityEvent.data_origin == data_origin)
    events = list(db.scalars(ev_stmt.order_by(SecurityEvent.timestamp)).all())

    alerts_created = 0
    duplicates_skipped = 0
    created_ids: list[str] = []

    for rule in rules:
        cond = rule.conditions or {}
        rule_type = cond.get("rule_type", "keyword_match")
        group_fields = list(cond.get("group_by") or ["hostname"])

        if rule_type == "threshold":
            target_cats = {c.lower() for c in cond.get("event_categories", [])}
            threshold = max(1, int(cond.get("threshold", 2)))
            window = timedelta(minutes=max(1, int(cond.get("window_minutes", 15))))
            check_followup = bool(cond.get("check_success_followup", False))

            grouped: dict[str, list[SecurityEvent]] = defaultdict(list)
            for ev in events:
                if target_cats and ev.event_category.lower() not in target_cats:
                    continue
                grouped[_group_label(ev, group_fields)].append(ev)

            for gkey, grp_events in grouped.items():
                grp_events.sort(key=lambda e: _utc(e.timestamp))
                # Sliding window check for bursting events.
                if len(grp_events) < threshold:
                    continue
                span = _utc(grp_events[-1].timestamp) - _utc(grp_events[0].timestamp)
                if span > window and threshold > 1:
                    # Cluster sequentially within window.
                    clusters: list[list[SecurityEvent]] = []
                    current: list[SecurityEvent] = [grp_events[0]]
                    for ev in grp_events[1:]:
                        if _utc(ev.timestamp) - _utc(current[0].timestamp) <= window:
                            current.append(ev)
                        else:
                            if len(current) >= threshold:
                                clusters.append(current)
                            current = [ev]
                    if len(current) >= threshold:
                        clusters.append(current)
                else:
                    clusters = [grp_events]

                for cluster in clusters:
                    followup_success = False
                    if check_followup:
                        last_ts = _utc(cluster[-1].timestamp)
                        src_ip = cluster[0].source_ip
                        host = cluster[0].hostname
                        followup_success = any(
                            e.event_category == "ssh_auth_success"
                            and e.source_ip == src_ip
                            and e.hostname == host
                            and _utc(e.timestamp) >= _utc(cluster[0].timestamp)
                            and _utc(e.timestamp) <= last_ts + window
                            for e in events
                        )
                    explanation = (
                        f"Rule {rule.rule_key} triggered: {len(cluster)} matching event(s) "
                        f"for {gkey} within {int(window.total_seconds() // 60)}m window "
                        f"(threshold={threshold})."
                    )
                    if followup_success:
                        explanation += " A subsequent successful SSH login from the same source IP was also observed."

                    alert, created = _upsert_alert(
                        db,
                        rule=rule,
                        events=cluster,
                        group_key=gkey,
                        title=f"{rule.name} ({cluster[0].source_ip or cluster[0].hostname or 'unknown'})",
                        explanation=explanation,
                        evidence={
                            "group_key": gkey,
                            "event_count": len(cluster),
                            "threshold": threshold,
                            "window_minutes": int(window.total_seconds() // 60),
                            "followup_success_observed": followup_success,
                            "sample_descriptions": [e.description for e in cluster[:5]],
                        },
                    )
                    if created and alert:
                        alerts_created += 1
                        created_ids.append(alert.id)
                    else:
                        duplicates_skipped += 1

        elif rule_type == "keyword_match":
            target_sources = {s.lower() for s in cond.get("source_systems", [])}
            target_cats = {c.lower() for c in cond.get("event_categories", [])}
            keywords = list(cond.get("keywords") or [])

            grouped_kw: dict[str, list[tuple[SecurityEvent, list[str]]]] = defaultdict(list)
            for ev in events:
                if target_sources and ev.source_system.lower() not in target_sources:
                    continue
                cat_match = bool(target_cats and ev.event_category.lower() in target_cats)
                kw_hits = _event_matches_keywords(ev, keywords)
                if (target_cats or keywords) and not (cat_match or kw_hits):
                    continue
                grouped_kw[_group_label(ev, group_fields)].append((ev, kw_hits))

            for gkey, pairs in grouped_kw.items():
                matched_events = [p[0] for p in pairs]
                all_hits = sorted({h for _, hits in pairs for h in hits})
                explanation = (
                    f"Rule {rule.rule_key} matched {len(matched_events)} event(s) for {gkey}."
                )
                if all_hits:
                    explanation += f" Matched keywords: {', '.join(all_hits)}."
                alert, created = _upsert_alert(
                    db,
                    rule=rule,
                    events=matched_events,
                    group_key=gkey,
                    title=f"{rule.name} ({matched_events[0].hostname or matched_events[0].source_ip or 'unknown'})",
                    explanation=explanation,
                    evidence={
                        "group_key": gkey,
                        "matched_keywords": all_hits,
                        "sample_descriptions": [e.description for e in matched_events[:5]],
                    },
                )
                if created and alert:
                    alerts_created += 1
                    created_ids.append(alert.id)
                else:
                    duplicates_skipped += 1

        elif rule_type == "network_or_ti":
            keywords = list(cond.get("keywords") or [])
            match_local_ti = bool(cond.get("match_local_ti", True))

            for ev in events:
                kw_hits = _event_matches_keywords(ev, keywords)
                ti_matches = []
                if match_local_ti:
                    candidates = extract_candidate_indicators_from_event(
                        source_ip=ev.source_ip,
                        destination_ip=ev.destination_ip,
                        metadata=ev.event_metadata,
                        description=ev.description,
                    )
                    ti_matches = lookup_indicators_in_db(db, candidates)

                if not kw_hits and not ti_matches:
                    continue

                gkey = _group_label(ev, group_fields)
                reasons = []
                if kw_hits:
                    reasons.append(f"network/C2 keywords ({', '.join(kw_hits)})")
                if ti_matches:
                    labels = [f"{m.indicator_type}:{m.value} ({m.threat_label})" for m in ti_matches]
                    reasons.append(f"local Threat Intel IOC match ({', '.join(labels)})")

                ti_max_conf = max((m.confidence for m in ti_matches), default=0.0)
                alert, created = _upsert_alert(
                    db,
                    rule=rule,
                    events=[ev],
                    group_key=gkey,
                    title=f"{rule.name} ({ev.source_ip or ev.destination_ip or ev.hostname or 'unknown'})",
                    explanation=f"Rule {rule.rule_key} triggered due to {' and '.join(reasons)}.",
                    evidence={
                        "matched_keywords": kw_hits,
                        "threat_intel_matches": [
                            {
                                "indicator_type": m.indicator_type,
                                "value": m.value,
                                "threat_label": m.threat_label,
                                "severity": m.severity,
                                "confidence": m.confidence,
                                "source": m.source,
                                "is_synthetic": m.is_synthetic,
                            }
                            for m in ti_matches
                        ],
                        "sample_descriptions": [ev.description],
                    },
                    ti_hits=len(ti_matches),
                    ti_max_conf=ti_max_conf,
                )
                if created and alert:
                    alerts_created += 1
                    created_ids.append(alert.id)
                else:
                    duplicates_skipped += 1

    db.add(
        AuditLog(
            actor=actor,
            action="detection.run",
            resource_type="alerts",
            outcome="success",
            details=(
                f"events_scanned={len(events)} rules_evaluated={len(rules)} "
                f"alerts_created={alerts_created} duplicates_skipped={duplicates_skipped}"
            ),
        )
    )
    db.commit()

    return {
        "rules_evaluated": len(rules),
        "events_scanned": len(events),
        "alerts_created": alerts_created,
        "duplicates_skipped": duplicates_skipped,
        "alert_ids": created_ids,
    }
