"""Phase 9 End-to-End Integration Tests covering Workflows A through E.

Runs real FastAPI routes against an isolated SQLite database with real bcrypt auth,
real RBAC enforcement, real telemetry parsing, real detection/correlation/risk/MITRE,
real dataset import/split/eval/export, and mocked Ollama (zero external dependency).
"""

from __future__ import annotations

from collections.abc import Generator

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.api.ai import get_ai_service
from app.core.config import Settings
from app.database.base import Base
from app.database.session import get_db
from app.main import create_app
from app.security.rate_limit import login_rate_limiter
from app.services.ai.ai_service import AIService
from app.services.ai.ollama_client import OllamaClient


@pytest.fixture()
def e2e_client() -> Generator[TestClient, None, None]:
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
                        '{"summary":"SSH brute force detected on web-01 (T1110.001).", '
                        '"observed_evidence":["source_ip=198.51.100.25", "hostname=web-01"], '
                        '"retrieved_knowledge":[], '
                        '"ai_interpretation":"Repeated failed SSH logins indicate password guessing.", '
                        '"uncertainty":["Confirm whether any subsequent login succeeded."], '
                        '"suggested_next_steps":["Review auth.log manually with human analyst."], '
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
    with TestClient(app) as client:
        yield client


def test_full_end_to_end_workflows_a_through_e(e2e_client: TestClient) -> None:
    c = e2e_client

    # --- Workflow E (part 1): Register bootstrap admin & login ---
    reg_admin = c.post(
        "/api/v1/auth/register",
        json={"username": "e2e_admin", "email": "admin@e2e.local", "password": "AdminPass#2026!"},
    )
    assert reg_admin.status_code == 201
    login_admin = c.post(
        "/api/v1/auth/login", json={"username": "e2e_admin", "password": "AdminPass#2026!"}
    )
    assert login_admin.status_code == 200
    admin_hdr = {"Authorization": f"Bearer {login_admin.json()['access_token']}"}
    assert c.get("/api/v1/auth/me", headers=admin_hdr).json()["role"] == "admin"

    # --- Workflow A: Telemetry ingestion, agents, normalized events & stats ---
    linux_log = (
        "2026-12-20T12:00:01+00:00 web-01 sshd[101]: Failed password for root from 198.51.100.25 port 50001 ssh2\n"
        "2026-12-20T12:00:02+00:00 web-01 sshd[102]: Failed password for admin from 198.51.100.25 port 50002 ssh2\n"
        "2026-12-20T12:00:03+00:00 web-01 sshd[103]: Failed password for root from 198.51.100.25 port 50003 ssh2\n"
    )
    ing = c.post(
        "/api/v1/events/ingest/linux",
        headers=admin_hdr,
        json={"payload": linux_log, "data_origin": "synthetic"},
    )
    assert ing.status_code == 201
    assert ing.json()["ingested"] == 3
    assert len(c.get("/api/v1/agents", headers=admin_hdr).json()) >= 1
    assert c.get("/api/v1/events/stats", headers=admin_hdr).json()["synthetic_events"] == 3

    # --- Workflow B: Detection, alert review, risk, MITRE & correlation ---
    det = c.post("/api/v1/detection/run", headers=admin_hdr, json={})
    assert det.status_code == 200
    assert det.json()["alerts_created"] >= 1
    alerts = c.get("/api/v1/alerts", headers=admin_hdr).json()["items"]
    assert len(alerts) >= 1
    alert_id = alerts[0]["id"]
    assert alerts[0]["risk_score"] > 0
    assert any(m["technique_id"].startswith("T1110") for m in alerts[0]["mitre_mappings"])
    assert c.patch(
        f"/api/v1/alerts/{alert_id}/status", headers=admin_hdr, json={"status": "investigating"}
    ).status_code == 200
    corr = c.post("/api/v1/correlation/run", headers=admin_hdr, json={"window_minutes": 30})
    assert corr.status_code == 200

    # --- Workflow C: AI alert investigation ---
    ai_res = c.post(f"/api/v1/ai/analyze/alert/{alert_id}", headers=admin_hdr, json={})
    assert ai_res.status_code == 200
    ai_body = ai_res.json()
    assert ai_body["fallback_used"] is False
    assert ai_body["response"]["human_review_required"] is True
    assert "web-01" in ai_body["response"]["summary"]

    # --- Workflow D: Dataset Intelligence import -> quality -> eval -> safe export ---
    csv_data = (
        b"timestamp,source_ip,dest_ip,event_category,description,attack_cat,label\n"
        b"2026-12-20T12:00:00Z,198.51.100.1,10.0.0.1,ssh_auth_failure,Failed password,SSH-Patator,1\n"
        b"2026-12-20T12:01:00Z,10.0.0.2,10.0.0.3,normal_flow,Benign HTTP,Normal,0\n"
    )
    imp = c.post(
        "/api/v1/datasets/import",
        headers=admin_hdr,
        files={"file": ("e2e.csv", csv_data, "text/csv")},
        data={"name": "E2E Sample", "source_kind": "synthetic", "verification_status": "VERIFIED"},
    )
    assert imp.status_code == 201
    ds_id = imp.json()["dataset"]["id"]
    assert c.get(f"/api/v1/datasets/{ds_id}/quality", headers=admin_hdr).status_code == 200
    assert c.post(f"/api/v1/datasets/{ds_id}/evaluate", headers=admin_hdr, json={"split": "all"}).status_code == 200
    exp = c.get(f"/api/v1/datasets/{ds_id}/export?format=csv", headers=admin_hdr)
    assert exp.status_code == 200
    assert "E2E Sample" in exp.text

    # --- Workflow E (part 2): Approve second user, assign role, enforce RBAC, revoke, audit ---
    reg_u = c.post(
        "/api/v1/auth/register",
        json={"username": "analyst1", "email": "analyst1@e2e.local", "password": "AnalystPass#2026!"},
    )
    assert reg_u.status_code == 201
    uid = reg_u.json()["id"]
    assert c.patch(
        f"/api/v1/admin/users/{uid}",
        headers=admin_hdr,
        json={"is_approved": True, "role": "soc_analyst"},
    ).status_code == 200
    login_u = c.post(
        "/api/v1/auth/login", json={"username": "analyst1", "password": "AnalystPass#2026!"}
    )
    u_hdr = {"Authorization": f"Bearer {login_u.json()['access_token']}"}
    assert c.get("/api/v1/alerts", headers=u_hdr).status_code == 200
    assert c.get("/api/v1/admin/users", headers=u_hdr).status_code == 403
    sessions = c.get("/api/v1/admin/sessions", headers=admin_hdr).json()
    target_sess = next(s for s in sessions if s["username"] == "analyst1")
    assert c.delete(f"/api/v1/admin/sessions/{target_sess['id']}", headers=admin_hdr).status_code == 204
    assert c.get("/api/v1/auth/me", headers=u_hdr).status_code == 401

    logs = c.get("/api/v1/admin/audit-logs?limit=100", headers=admin_hdr).json()
    actions = {item["action"] for item in logs}
    assert {
        "auth.register",
        "auth.login",
        "alert.status_update",
        "ai.analyze_alert",
        "dataset.import",
        "admin.user_update",
        "admin.session_revoke",
        "authz.denied",
    }.issubset(actions)
