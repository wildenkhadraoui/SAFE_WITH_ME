"""Phase 10 tests: Incident lifecycle, timeline, collaboration, simulated response,
bulk alert triage, integrations health, role-aware settings, and safe CSV/JSON reporting.
"""

from __future__ import annotations

from collections.abc import Generator

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.api.ai import get_ai_service
from app.core.config import Settings
from app.database.base import Base
from app.database.session import get_db
from app.main import create_app
from app.models.foundation import AuditLog
from app.security.rate_limit import login_rate_limiter
from app.services.ai.ai_service import AIService
from app.services.ai.ollama_client import OllamaClient


@pytest.fixture()
def ops_env() -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    login_rate_limiter.reset()
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    def _mock_ollama(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen2.5:1.5b"}]})
        return httpx.Response(
            200,
            json={
                "model": "qwen2.5:1.5b",
                "message": {
                    "content": (
                        '{"summary":"Advisory case summary from observed fields.", '
                        '"observed_evidence":["severity=high"], '
                        '"retrieved_knowledge":[], '
                        '"ai_interpretation":"Manual review required.", '
                        '"uncertainty":["Host process tree missing."], '
                        '"suggested_next_steps":["Check auth.log manually."], '
                        '"confidence_note":"Advisory only."}'
                    )
                },
            },
        )

    def _mock_ai_service() -> AIService:
        cfg = Settings(_env_file=None, rag_enabled=False, ai_enabled=True)
        cli = OllamaClient(
            base_url="http://localhost:11434",
            model_name="qwen2.5:1.5b",
            transport=httpx.MockTransport(_mock_ollama),
        )
        return AIService(settings=cfg, client=cli)

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_ai_service] = _mock_ai_service
    yield TestClient(app), TestingSession


def _bootstrap_users(client: TestClient) -> tuple[dict[str, str], dict[str, str]]:
    # First registered user becomes approved admin.
    r = client.post(
        "/api/v1/auth/register",
        json={
            "username": "soc_admin",
            "email": "admin@safewithme.local",
            "password": "StrongAdmin#2026!",
            "full_name": "SOC Admin",
        },
    )
    assert r.status_code == 201, r.text
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"username": "soc_admin", "password": "StrongAdmin#2026!"},
    )
    assert admin_login.status_code == 200
    admin_hdr = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    # Second user starts pending viewer; approve it as viewer.
    r2 = client.post(
        "/api/v1/auth/register",
        json={
            "username": "soc_viewer",
            "email": "viewer@safewithme.local",
            "password": "StrongViewer#2026!",
            "full_name": "SOC Viewer",
        },
    )
    assert r2.status_code == 201
    viewer_id = r2.json()["id"]
    upd = client.patch(
        f"/api/v1/admin/users/{viewer_id}",
        json={"is_approved": True, "role": "viewer"},
        headers=admin_hdr,
    )
    assert upd.status_code == 200
    viewer_login = client.post(
        "/api/v1/auth/login",
        json={"username": "soc_viewer", "password": "StrongViewer#2026!"},
    )
    assert viewer_login.status_code == 200
    viewer_hdr = {"Authorization": f"Bearer {viewer_login.json()['access_token']}"}
    return admin_hdr, viewer_hdr


def test_incident_lifecycle_timeline_collaboration_and_safe_export(ops_env) -> None:
    client, db_factory = ops_env
    admin_hdr, viewer_hdr = _bootstrap_users(client)

    # Create manual incident case
    created = client.post(
        "/api/v1/incidents",
        json={
            "title": "Suspicious SSH Spray on bastion-01",
            "description": "Investigating repeated login failures.",
            "category": "credential_access",
            "severity": "high",
            "mitre_technique_ids": ["T1110.001"],
            "tags": ["ssh", "triage"],
            "data_origin": "synthetic",
        },
        headers=admin_hdr,
    )
    assert created.status_code == 201, created.text
    case_id = created.json()["id"]
    assert created.json()["status"] == "new"
    assert created.json()["owner_username"] == "soc_admin"

    # Update status: investigating -> closed -> reopened (open) + reassign
    u1 = client.patch(
        f"/api/v1/incidents/{case_id}",
        json={"status": "investigating", "owner_username": "tier2_lead", "resolution_notes": "Checking logs."},
        headers=admin_hdr,
    )
    assert u1.status_code == 200
    assert u1.json()["status"] == "investigating"
    assert u1.json()["owner_username"] == "tier2_lead"

    u_close = client.patch(f"/api/v1/incidents/{case_id}", json={"status": "closed"}, headers=admin_hdr)
    assert u_close.status_code == 200
    assert u_close.json()["closed_at"] is not None

    u_reopen = client.patch(f"/api/v1/incidents/{case_id}", json={"status": "open"}, headers=admin_hdr)
    assert u_reopen.status_code == 200
    assert u_reopen.json()["closed_at"] is None

    # Collaboration note (with CSV formula injection payload to test CWE-1236 neutralization)
    note = client.post(
        f"/api/v1/incidents/{case_id}/notes",
        json={"activity_type": "comment", "content": "=HYPERLINK('http://evil.example')"},
        headers=admin_hdr,
    )
    assert note.status_code == 200

    # Attach evidence
    ev = client.post(
        f"/api/v1/incidents/{case_id}/evidence",
        json={"label": "Source IP", "value": "198.51.100.77", "source": "auth.log"},
        headers=admin_hdr,
    )
    assert ev.status_code == 200
    assert len(ev.json()["evidence_items"]) == 1

    # Advisory AI summary attached to timeline with source_type="ai"
    ai_res = client.post(f"/api/v1/incidents/{case_id}/ai-summarize", headers=admin_hdr)
    assert ai_res.status_code == 200
    assert ai_res.json()["ai_summary"] is not None
    source_types = {a["source_type"] for a in ai_res.json()["activities"]}
    assert {"system", "analyst", "ai"}.issubset(source_types)

    # Safe CSV & JSON export (verify leading '=' formula is neutralized)
    csv_resp = client.get(f"/api/v1/incidents/{case_id}/export?format=csv", headers=viewer_hdr)
    assert csv_resp.status_code == 200
    assert "'=HYPERLINK" in csv_resp.text
    json_resp = client.get(f"/api/v1/incidents/{case_id}/export?format=json", headers=viewer_hdr)
    assert json_resp.status_code == 200
    assert json_resp.json()["id"] == case_id

    # Controlled Response Simulation (strictly SIMULATED, approval required)
    req_act = client.post(
        f"/api/v1/incidents/{case_id}/response-actions",
        json={"action_type": "block_ip", "target": "198.51.100.77", "reason": "Repeated SSH failures"},
        headers=admin_hdr,
    )
    assert req_act.status_code == 201
    action = req_act.json()
    assert action["status"] == "pending_approval"
    assert action["is_simulated"] is True
    assert action["execution_mode"] == "SIMULATED"

    # Approve simulation
    app_act = client.post(
        f"/api/v1/incidents/{case_id}/response-actions/{action['id']}/decision",
        json={"decision": "approve", "note": "Approved for tabletop simulation."},
        headers=admin_hdr,
    )
    assert app_act.status_code == 200
    assert app_act.json()["status"] == "approved_simulated"
    assert app_act.json()["approved_by"] == "soc_admin"
    assert "SIMULATED" in app_act.json()["simulated_result"]

    # Double decision returns 409 Conflict
    dup = client.post(
        f"/api/v1/incidents/{case_id}/response-actions/{action['id']}/decision",
        json={"decision": "reject"},
        headers=admin_hdr,
    )
    assert dup.status_code == 409

    # Reject flow on second simulated action
    req_act2 = client.post(
        f"/api/v1/incidents/{case_id}/response-actions",
        json={"action_type": "contain_host", "target": "bastion-01", "reason": "Unverified"},
        headers=admin_hdr,
    )
    assert req_act2.status_code == 201
    rej = client.post(
        f"/api/v1/incidents/{case_id}/response-actions/{req_act2.json()['id']}/decision",
        json={"decision": "reject", "note": "Insufficient evidence."},
        headers=admin_hdr,
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "rejected"

    # Viewer RBAC restrictions: read allowed (200), mutate forbidden (403)
    assert client.get("/api/v1/incidents", headers=viewer_hdr).status_code == 200
    assert (
        client.post(
            "/api/v1/incidents",
            json={"title": "Unauthorized", "severity": "low"},
            headers=viewer_hdr,
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/incidents/{case_id}",
            json={"status": "resolved"},
            headers=viewer_hdr,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/incidents/{case_id}/response-actions",
            json={"action_type": "escalate", "target": "tier2"},
            headers=viewer_hdr,
        ).status_code
        == 403
    )

    # Audit trail persisted
    with db_factory() as db:
        actions = {row.action for row in db.scalars(select(AuditLog)).all()}
    assert {
        "incident.create",
        "incident.update",
        "incident.comment",
        "incident.evidence_add",
        "response_sim.request",
        "response_sim.approve",
        "response_sim.reject",
    }.issubset(actions)


def test_promote_correlation_and_bulk_alert_triage(ops_env) -> None:
    client, db_factory = ops_env
    admin_hdr, viewer_hdr = _bootstrap_users(client)

    # Ingest synthetic SSH failures -> detect -> correlate
    ssh_logs = "\n".join(
        [
            "Dec 20 11:00:01 bastion-01 sshd[101]: Failed password for invalid user admin from 198.51.100.55 port 50001 ssh2",
            "Dec 20 11:00:05 bastion-01 sshd[102]: Failed password for invalid user root from 198.51.100.55 port 50002 ssh2",
            "Dec 20 11:00:09 bastion-01 sshd[103]: Failed password for invalid user test from 198.51.100.55 port 50003 ssh2",
            "Dec 20 11:00:12 bastion-01 sshd[104]: Failed password for root from 198.51.100.55 port 50004 ssh2",
            "Dec 20 11:00:16 bastion-01 sshd[105]: Failed password for root from 198.51.100.55 port 50005 ssh2",
        ]
    )
    ing = client.post(
        "/api/v1/events/ingest/linux",
        json={"payload": ssh_logs, "data_origin": "synthetic"},
        headers=admin_hdr,
    )
    assert ing.status_code == 201, ing.text

    det = client.post("/api/v1/detection/run", json={"data_origin": "synthetic"}, headers=admin_hdr)
    assert det.status_code == 200
    assert det.json()["alerts_created"] >= 1

    corr = client.post("/api/v1/correlation/run", json={"window_minutes": 30}, headers=admin_hdr)
    assert corr.status_code == 200
    corr_list = client.get("/api/v1/correlation", headers=admin_hdr).json()["items"]
    assert len(corr_list) >= 1

    promoted = client.post(
        f"/api/v1/incidents/from-correlation/{corr_list[0]['id']}",
        headers=admin_hdr,
    )
    assert promoted.status_code == 201
    assert promoted.json()["correlated_incident_id"] == corr_list[0]["id"]
    assert promoted.json()["data_origin"] == "synthetic"

    # Bulk alert triage
    alerts = client.get("/api/v1/alerts", headers=admin_hdr).json()["items"]
    assert len(alerts) >= 1
    alert_ids = [a["id"] for a in alerts]

    assert (
        client.post(
            "/api/v1/alerts/bulk-status",
            json={"alert_ids": alert_ids, "status": "investigating"},
            headers=viewer_hdr,
        ).status_code
        == 403
    )
    bulk = client.post(
        "/api/v1/alerts/bulk-status",
        json={"alert_ids": alert_ids, "status": "investigating"},
        headers=admin_hdr,
    )
    assert bulk.status_code == 200
    assert bulk.json()["updated"] == len(alert_ids)
    with db_factory() as db:
        audit_actions = [r.action for r in db.scalars(select(AuditLog)).all()]
    assert "alert.bulk_status_update" in audit_actions


def test_integrations_settings_and_soc_reports(ops_env, monkeypatch) -> None:
    client, _ = ops_env
    admin_hdr, viewer_hdr = _bootstrap_users(client)

    # Avoid real network probes in unit test
    monkeypatch.setattr(
        "app.api.operations._get_cached_ollama_health",
        lambda: {
            "name": "Ollama Local AI (qwen2.5:1.5b)",
            "category": "Local AI",
            "configured": True,
            "enabled": True,
            "status": "ready",
            "healthy": True,
            "endpoint": "http://localhost:11434",
            "last_error": None,
        },
    )

    integ = client.get("/api/v1/operations/integrations", headers=viewer_hdr)
    assert integ.status_code == 200
    names = [i["name"] for i in integ.json()]
    assert "Wazuh SIEM" in names
    assert "Suricata IDS (EVE JSON Parser)" in names
    raw = integ.text.lower()
    assert "password" not in raw or "wazuh_api_password" in raw
    assert "secret_key" not in raw

    # Admin sees security thresholds; viewer gets redacted "admin_only"
    s_admin = client.get("/api/v1/operations/settings", headers=admin_hdr).json()
    assert s_admin["security_config"]["autonomous_response_enabled"] is False
    assert s_admin["security_config"]["session_ttl_minutes"] is not None
    assert s_admin["security_config"]["login_rate_limit"] != "admin_only"

    s_viewer = client.get("/api/v1/operations/settings", headers=viewer_hdr).json()
    assert s_viewer["security_config"]["session_ttl_minutes"] is None
    assert s_viewer["security_config"]["login_rate_limit"] == "admin_only"
    assert s_viewer["security_config"]["account_lockout"] == "admin_only"

    # SOC operational report & export
    rep = client.get("/api/v1/operations/reports/summary", headers=viewer_hdr)
    assert rep.status_code == 200
    assert "managed_incidents_total" in rep.json()
    csv_rep = client.get("/api/v1/operations/reports/export?format=csv", headers=viewer_hdr)
    assert csv_rep.status_code == 200
    assert "events_total" in csv_rep.text
