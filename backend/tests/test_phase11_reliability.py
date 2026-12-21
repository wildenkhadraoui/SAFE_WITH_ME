"""Phase 11 tests: production config validation, structured logging & secret redaction,
correlation IDs, cached dependency health, and backup/restore manifest verification.
"""

from __future__ import annotations

import importlib.util
import json
import logging
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api import health as health_api
from app.core.config import Settings
from app.core.logging import (
    JsonLogFormatter,
    SensitiveDataFilter,
    redact_sensitive_text,
    sanitize_request_id,
)
from app.main import create_app


def _load_backup_verify_module():
    script_path = Path(__file__).resolve().parents[2] / "scripts" / "backup_verify.py"
    spec = importlib.util.spec_from_file_location("backup_verify", script_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_production_config_validation_rejects_insecure_defaults() -> None:
    insecure = Settings(
        _env_file=None,
        app_env="production",
        app_debug=True,
        secret_key="dev-only-insecure-placeholder-change-me",
        database_url="postgresql+psycopg://u:change_me_dev_only@localhost:5432/db",
        cors_origins="*",
        enable_autonomous_response=True,
    )
    errs = insecure.validate_production_readiness()
    assert len(errs) >= 5
    assert any("APP_DEBUG" in e for e in errs)
    assert any("ENABLE_AUTONOMOUS_RESPONSE" in e for e in errs)
    assert any("SECRET_KEY" in e for e in errs)
    assert any("DATABASE_URL" in e for e in errs)
    assert any("CORS_ORIGINS" in e for e in errs)

    secure = Settings(
        _env_file=None,
        app_env="production",
        app_debug=False,
        secret_key="A" * 48,
        database_url="postgresql+psycopg://soc:RealStrongRandomPwd99@db:5432/safe_with_me",
        cors_origins="https://soc.internal.example",
        enable_autonomous_response=False,
    )
    assert secure.validate_production_readiness() == []

    # Development mode allows local placeholders.
    dev = Settings(_env_file=None, app_env="development")
    assert dev.validate_production_readiness() == []


def test_sensitive_logging_redaction_and_json_formatter() -> None:
    raw = (
        "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.abc.def "
        "password=SuperSecretValue123! api_key='vt_9876543210abcdef' "
        "postgresql+psycopg://soc:DbSecret99@localhost:5432/safe_with_me"
    )
    redacted = redact_sensitive_text(raw)
    assert "eyJhbGci" not in redacted
    assert "SuperSecretValue123" not in redacted
    assert "vt_9876543210abcdef" not in redacted
    assert "DbSecret99" not in redacted
    assert "[REDACTED]" in redacted

    record = logging.LogRecord(
        name="app.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="login failed password=%s",
        args=("TopSecretPass!",),
        exc_info=None,
    )
    record.request_id = "req-1234"
    record.method = "POST"
    record.path = "/api/v1/auth/login"
    record.status_code = 401
    record.duration_ms = 12.5
    assert SensitiveDataFilter().filter(record) is True
    assert "TopSecretPass!" not in record.getMessage()

    formatted = JsonLogFormatter().format(record)
    parsed = json.loads(formatted)
    assert parsed["request_id"] == "req-1234"
    assert parsed["status_code"] == 401
    assert "TopSecretPass!" not in formatted


def test_request_correlation_id_propagation_and_sanitization() -> None:
    assert sanitize_request_id("trace-abc_123.ok") == "trace-abc_123.ok"
    # Invalid / injection-like header values must be replaced with a safe UUID4 hex.
    generated = sanitize_request_id("bad\r\nheader;value")
    assert "\r" not in generated and len(generated) == 32

    client = TestClient(create_app())
    r1 = client.get("/api/v1/health", headers={"X-Request-ID": "phase11-trace-01"})
    assert r1.status_code == 200
    assert r1.headers.get("X-Request-ID") == "phase11-trace-01"

    r2 = client.get("/api/v1/health", headers={"X-Request-ID": "invalid space!"})
    assert r2.status_code == 200
    assert r2.headers.get("X-Request-ID") != "invalid space!"
    assert len(r2.headers.get("X-Request-ID", "")) == 32


def test_health_dependencies_endpoint_truthful_status_and_caching(monkeypatch) -> None:
    # Reset cache before test.
    health_api._DEPS_CACHE["ts"] = 0.0
    health_api._DEPS_CACHE["payload"] = None

    calls = {"ollama": 0}

    class _FakeOllama:
        def check_health(self, ai_enabled: bool = True):
            calls["ollama"] += 1
            return SimpleNamespace(reachable=True, model_available=True, message="OK")

    monkeypatch.setattr(health_api, "check_database_connection", lambda: (False, "OperationalError"))
    monkeypatch.setattr(health_api.OllamaClient, "from_settings", lambda _s: _FakeOllama())
    monkeypatch.setattr(
        health_api,
        "get_vector_store",
        lambda _s: SimpleNamespace(health=lambda: SimpleNamespace(available=True, message="Ready", status="ready")),
    )
    monkeypatch.setattr(
        health_api,
        "get_embedding_provider",
        lambda _s: SimpleNamespace(health=lambda: SimpleNamespace(available=True, message="Ready", status="ready")),
    )

    client = TestClient(create_app())
    r1 = client.get("/api/v1/health/dependencies")
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["cached"] is False
    assert b1["overall_status"] == "unavailable"
    assert b1["dependencies"]["postgresql"]["status"] == "unavailable"
    assert b1["dependencies"]["ollama"]["status"] == "healthy"
    assert b1["dependencies"]["ai_model"]["status"] == "healthy"
    assert b1["dependencies"]["chromadb"]["status"] == "healthy"
    assert b1["dependencies"]["embedding_model"]["status"] == "healthy"
    assert calls["ollama"] == 1

    # Second call within TTL must return cached payload without re-probing Ollama.
    r2 = client.get("/api/v1/health/dependencies")
    assert r2.status_code == 200
    assert r2.json()["cached"] is True
    assert calls["ollama"] == 1


def test_backup_manifest_build_verify_tamper_and_no_overwrite(tmp_path: Path) -> None:
    bv = _load_backup_verify_module()
    src_db = tmp_path / "safe_with_me.sql"
    src_db.write_text("-- SQL dump fixture\nSELECT 1;\n", encoding="utf-8")
    src_chroma = tmp_path / "chroma_src"
    src_chroma.mkdir()
    (src_chroma / "index.bin").write_bytes(b"vector-data")

    out_root = tmp_path / "backups"
    backup_dir = bv.create_archive_backup(
        output_root=out_root,
        sources={"postgres/safe_with_me.sql": src_db, "chroma_db": src_chroma},
        timestamp="20261221_010000",
        alembic_head="0008_phase10_incidents_response",
    )
    assert (backup_dir / "manifest.json").is_file()

    # Refuses to overwrite existing backup directory.
    try:
        bv.create_archive_backup(
            output_root=out_root,
            sources={"postgres/safe_with_me.sql": src_db},
            timestamp="20261221_010000",
        )
        raise AssertionError("Expected FileExistsError when refusing overwrite")
    except FileExistsError:
        pass

    # Valid manifest verifies cleanly.
    ok = bv.verify_manifest(backup_dir)
    assert ok["valid"] is True
    assert ok["checked_files"] == 2

    # Tampering triggers SHA-256 mismatch failure.
    (backup_dir / "chroma_db" / "index.bin").write_bytes(b"CORRUPTED")
    bad = bv.verify_manifest(backup_dir)
    assert bad["valid"] is False
    assert any("SHA-256 mismatch" in e for e in bad["errors"])
