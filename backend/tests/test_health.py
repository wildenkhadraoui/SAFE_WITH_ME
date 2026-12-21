"""Pytest suite for Phase 1 foundation endpoints and safety guardrails."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect

import app.models  # noqa: F401
from app.core.config import Settings
from app.database.base import Base
from app.database.session import check_database_connection
from app.main import create_app


def _client() -> TestClient:
    return TestClient(create_app())


def test_root_identity() -> None:
    resp = _client().get("/")
    assert resp.status_code == 200
    body = resp.json()
    assert body["app"] == "SAFE_WITH_ME"
    assert "SAFE_WITH_ME" in body["title"]


def test_health_endpoint() -> None:
    resp = _client().get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["app_name"] == "SAFE_WITH_ME"
    assert "Phase 16" in data["phase"]
    assert "timestamp_utc" in data


def test_readiness_endpoint_reports_real_db_status(monkeypatch) -> None:
    monkeypatch.setattr("app.api.health.check_database_connection", lambda: (True, None))
    ok_resp = _client().get("/api/v1/health/ready")
    assert ok_resp.status_code == 200
    assert ok_resp.json()["status"] == "ready"
    assert ok_resp.json()["database_connected"] is True

    monkeypatch.setattr(
        "app.api.health.check_database_connection",
        lambda: (False, "OperationalError"),
    )
    fail_resp = _client().get("/api/v1/health/ready")
    assert fail_resp.status_code == 503
    assert fail_resp.json()["status"] == "degraded"
    assert fail_resp.json()["database_connected"] is False
    assert fail_resp.json()["database_error"] == "OperationalError"


def test_system_status_has_no_fabricated_metrics(monkeypatch) -> None:
    monkeypatch.setattr("app.api.system.check_database_connection", lambda: (False, "Offline"))
    resp = _client().get("/api/v1/system/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["app_name"] == "SAFE_WITH_ME"
    assert data["ai_experiment_status"] == "no_active_comparison"
    assert data["safety"]["autonomous_response_enabled"] is False
    assert data["safety"]["simulation_mode"] is True

    # All telemetry counts must be zero before Phase 2 ingestion.
    for value in data["metrics"].values():
        assert value == 0

    # Ensure secrets are never exposed in response text.
    raw = resp.text.lower()
    assert "virustotal_api_key" not in raw
    assert "secret_key" not in raw
    assert "database_url" not in raw


def test_default_safety_guardrails() -> None:
    cfg = Settings(_env_file=None)
    assert cfg.enable_autonomous_response is False
    assert cfg.response_simulation_mode is True


def test_sqlite_metadata_and_connectivity() -> None:
    sqlite_engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=sqlite_engine)
    ok, err = check_database_connection(sqlite_engine)
    assert ok is True
    assert err is None

    table_names = set(inspect(sqlite_engine).get_table_names())
    assert {"integrations", "audit_logs"}.issubset(table_names)
