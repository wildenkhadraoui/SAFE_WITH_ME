"""Unit and integration tests for Phase 3 detection, correlation, risk, MITRE, and threat intel."""

from __future__ import annotations

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.database.base import Base
from app.database.session import get_db
from app.main import create_app
from app.services.risk_scoring import compute_risk_score, validate_weights
from app.threat_intelligence.service import normalize_indicator_value


@pytest.fixture()
def phase3_client() -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    from app.models.auth import User
    from app.security.deps import get_current_user

    app.dependency_overrides[get_current_user] = lambda: User(
        id="test-admin", username="test_admin", email="admin@test.local",
        password_hash="x", role="admin", is_active=True, is_approved=True,
    )
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def test_risk_scoring_bounds_and_explainability() -> None:
    score_low, bd_low = compute_risk_score(severity="info", event_count=1, confidence=0.5)
    assert 0.0 <= score_low <= 100.0
    assert bd_low["threat_intel_hits"] == 0
    assert bd_low["factors"]["threat_intel_score"] == 0.0
    assert bd_low["asset_criticality_defaulted"] is True

    score_high, bd_high = compute_risk_score(
        severity="critical",
        event_count=12,
        confidence=0.95,
        correlated_alert_count=4,
        shared_indicator_count=3,
        threat_intel_hits=2,
        threat_intel_max_confidence=0.9,
        asset_criticality=90.0,
    )
    assert score_high > score_low
    assert score_high <= 100.0
    assert bd_high["risk_tier"] in {"high", "critical"}
    assert set(bd_high["contributions"].keys()) == {
        "severity",
        "correlation",
        "threat_intel",
        "asset_criticality",
        "evidence_confidence",
    }

    with pytest.raises(ValueError):
        validate_weights({"severity": 0, "correlation": 0, "threat_intel": 0, "asset_criticality": 0, "evidence_confidence": 0})


def test_indicator_normalization_validation() -> None:
    assert normalize_indicator_value("ip", "198.51.100.44") == "198.51.100.44"
    assert normalize_indicator_value("domain", "EXAMPLE.INVALID.") == "example.invalid"
    assert normalize_indicator_value("url", "https://example.invalid/beacon") == "https://example.invalid/beacon"
    sha = "a" * 64
    assert normalize_indicator_value("hash", sha.upper()) == sha

    for bad_type, bad_val in [
        ("ip", "not-an-ip"),
        ("domain", "bad domain"),
        ("url", "ftp://example.com"),
        ("hash", "12345"),
    ]:
        with pytest.raises(ValueError):
            normalize_indicator_value(bad_type, bad_val)


def test_end_to_end_detection_dedup_correlation_mitre_and_ti(phase3_client: TestClient) -> None:
    # 1. Seed a synthetic IOC matching a C2 IP.
    ioc_resp = phase3_client.post(
        "/api/v1/threat-intel/indicators",
        json={
            "indicator_type": "ip",
            "value": "198.51.100.44",
            "severity": "critical",
            "confidence": 0.9,
            "threat_label": "Synthetic SSH Brute Force Source",
            "is_synthetic": True,
        },
    )
    assert ioc_resp.status_code == 201
    # Duplicate IOC rejected with 409.
    dup_ioc = phase3_client.post(
        "/api/v1/threat-intel/indicators",
        json={
            "indicator_type": "ip",
            "value": "198.51.100.44",
            "severity": "critical",
            "confidence": 0.9,
            "threat_label": "Duplicate",
            "is_synthetic": True,
        },
    )
    assert dup_ioc.status_code == 409

    # 2. Ingest synthetic Linux SSH brute force + followup success, plus Suricata scan.
    linux_lines = "\n".join(
        [
            "2026-12-20T11:02:10+00:00 linux-srv-01 sshd[10]: Failed password for invalid user admin from 198.51.100.44 port 54322 ssh2",
            "2026-12-20T11:02:20+00:00 linux-srv-01 sshd[11]: Failed password for root from 198.51.100.44 port 54323 ssh2",
            "2026-12-20T11:03:00+00:00 linux-srv-01 sshd[12]: Accepted password for root from 198.51.100.44 port 54324 ssh2",
        ]
    )
    assert (
        phase3_client.post(
            "/api/v1/events/ingest/linux",
            json={"payload": linux_lines, "data_origin": "synthetic"},
        ).status_code
        == 201
    )
    assert (
        phase3_client.post(
            "/api/v1/events/ingest/suricata",
            json={
                "payload": {
                    "timestamp": "2026-12-20T11:01:00Z",
                    "event_type": "alert",
                    "src_ip": "198.51.100.44",
                    "dest_ip": "10.0.10.25",
                    "proto": "TCP",
                    "alert": {"signature_id": 2001219, "signature": "ET SCAN SSH Scan", "severity": 2},
                },
                "default_hostname": "linux-srv-01",
                "data_origin": "synthetic",
            },
        ).status_code
        == 201
    )

    # 3. Verify rules seeded & run detection engine twice (second run must dedup).
    rules = phase3_client.get("/api/v1/detection-rules").json()
    assert len(rules) >= 5

    run1 = phase3_client.post("/api/v1/detection/run").json()
    assert run1["alerts_created"] >= 3  # SSH brute force, Suricata scan, TI match
    assert run1["duplicates_skipped"] == 0

    run2 = phase3_client.post("/api/v1/detection/run").json()
    assert run2["alerts_created"] == 0
    assert run2["duplicates_skipped"] >= 3

    # 4. Inspect alerts for SSH followup success & TI enrichment.
    alerts_resp = phase3_client.get("/api/v1/alerts?sort_by=risk_score&sort_order=desc").json()
    assert alerts_resp["total"] >= 3
    ssh_alert = next(a for a in alerts_resp["items"] if a["rule_key"] == "RULE-SSH-BRUTE-FORCE")
    assert ssh_alert["evidence"]["followup_success_observed"] is True
    assert ssh_alert["is_synthetic"] is True

    ti_alert = next(a for a in alerts_resp["items"] if a["rule_key"] == "RULE-SUSPICIOUS-NETWORK")
    assert ti_alert["risk_breakdown"]["threat_intel_hits"] >= 1

    # 5. Run correlation engine twice (clusters shared IP/host, deduplicates on rerun).
    corr1 = phase3_client.post("/api/v1/correlation/run", json={"window_minutes": 30}).json()
    assert corr1["incidents_created"] == 1
    corr2 = phase3_client.post("/api/v1/correlation/run", json={"window_minutes": 30}).json()
    assert corr2["incidents_created"] == 0
    assert corr2["duplicates_skipped"] == 1

    correlated = phase3_client.get("/api/v1/correlation").json()
    assert correlated["total"] == 1
    inc = correlated["items"][0]
    assert "198.51.100.44" in inc["related_ips"]
    assert "shared source IP 198.51.100.44" in inc["correlation_reason"]

    # 6. Verify MITRE mappings & Risk summary.
    mitre = phase3_client.get("/api/v1/mitre/techniques").json()
    t1110 = next(t for t in mitre if t["technique_id"] == "T1110")
    assert t1110["alert_count"] >= 1

    risk = phase3_client.get("/api/v1/risk/summary").json()
    assert risk["total_alerts_scored"] >= 3
    assert risk["max_alert_risk"] > 0

    # 7. Verify IOC lookup returns local match and unconfigured external provider status.
    lookup = phase3_client.get("/api/v1/threat-intel/lookup?value=198.51.100.44").json()
    assert lookup["matched"] is True
    assert lookup["matches"][0]["external_enrichment"]["providers"]["virustotal"]["status"] == "not_configured"


def test_rule_disable_prevents_alerts(phase3_client: TestClient) -> None:
    phase3_client.get("/api/v1/detection-rules")
    patch = phase3_client.patch(
        "/api/v1/detection-rules/RULE-PRIVILEGE-SUDO",
        json={"enabled": False},
    )
    assert patch.status_code == 200
    assert patch.json()["enabled"] is False

    phase3_client.post(
        "/api/v1/events/ingest/linux",
        json={
            "payload": "2026-12-20T12:00:00+00:00 srv1 sudo[12]: bob : TTY=pts/0 ; COMMAND=/usr/bin/ls",
            "data_origin": "synthetic",
        },
    )
    run = phase3_client.post("/api/v1/detection/run", json={"rule_keys": ["RULE-PRIVILEGE-SUDO"]}).json()
    assert run["rules_evaluated"] == 0
    assert run["alerts_created"] == 0
