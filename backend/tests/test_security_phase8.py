"""Phase 8 comprehensive security, authentication, RBAC, audit, and AI hardening tests."""

from __future__ import annotations

import json
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.database.base import Base
from app.database.session import get_db
from app.main import create_app
from app.models.auth import User, UserSession
from app.models.detection import MitreTechnique
from app.models.foundation import AuditLog
from app.security.passwords import (
    hash_password,
    hash_session_token,
    validate_password_strength,
    verify_password,
)
from app.security.rate_limit import login_rate_limiter
from app.services.ai.ai_service import validate_emitted_mitre_ids
from app.services.ai.context_builder import detect_prompt_injection_signals


@pytest.fixture()
def sec_client() -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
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

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as client:
        yield client, TestingSession


def _register_and_login(
    client: TestClient,
    username: str,
    email: str,
    password: str,
) -> tuple[dict, str | None]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"username": username, "email": email, "password": password, "full_name": username},
    )
    assert reg.status_code == 201
    user = reg.json()
    assert "password_hash" not in reg.text
    if user["is_approved"]:
        login = client.post("/api/v1/auth/login", json={"username": username, "password": password})
        assert login.status_code == 200
        return user, login.json()["access_token"]
    return user, None


def test_password_policy_and_bcrypt_hashing() -> None:
    assert validate_password_strength("short") != []
    assert validate_password_strength("NoDigitsOrSymbol!") != []
    assert validate_password_strength("StrongPass#2026") == []

    h = hash_password("StrongPass#2026")
    assert h.startswith("$2")
    assert verify_password("StrongPass#2026", h) is True
    assert verify_password("WrongPass#2026", h) is False


def test_unauthenticated_requests_rejected_and_security_headers_present(sec_client) -> None:
    client, _ = sec_client
    for path in (
        "/api/v1/events",
        "/api/v1/alerts",
        "/api/v1/agents",
        "/api/v1/datasets",
        "/api/v1/rag/documents",
        "/api/v1/ai/health",
        "/api/v1/ai/evaluation/summary",
        "/api/v1/admin/users",
        "/api/v1/admin/audit-logs",
    ):
        resp = client.get(path)
        assert resp.status_code == 401, f"Expected 401 for {path}, got {resp.status_code}"
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"
        assert resp.headers.get("X-Frame-Options") == "DENY"
        assert resp.headers.get("Referrer-Policy") == "no-referrer"
        assert resp.headers.get("Cache-Control") == "no-store"


def test_bootstrap_admin_approval_rbac_and_privilege_escalation_blocked(sec_client) -> None:
    client, session_factory = sec_client

    # First user becomes bootstrap admin automatically.
    admin_user, admin_tok = _register_and_login(
        client, "admin1", "admin1@example.org", "AdminPass#2026!"
    )
    assert admin_user["role"] == "admin"
    assert admin_user["is_approved"] is True
    assert admin_tok is not None
    admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

    # Second user defaults to unapproved viewer.
    viewer_user, _ = _register_and_login(
        client, "viewer1", "viewer1@example.org", "ViewerPass#2026!"
    )
    assert viewer_user["role"] == "viewer"
    assert viewer_user["is_approved"] is False

    # Unapproved user cannot log in.
    blocked = client.post("/api/v1/auth/login", json={"username": "viewer1", "password": "ViewerPass#2026!"})
    assert blocked.status_code == 403

    # Admin approves viewer1.
    approve = client.patch(
        f"/api/v1/admin/users/{viewer_user['id']}",
        headers=admin_hdr,
        json={"is_approved": True},
    )
    assert approve.status_code == 200
    assert approve.json()["is_approved"] is True

    # Viewer logs in.
    vlogin = client.post("/api/v1/auth/login", json={"username": "viewer1", "password": "ViewerPass#2026!"})
    assert vlogin.status_code == 200
    viewer_hdr = {"Authorization": f"Bearer {vlogin.json()['access_token']}"}

    # Viewer CAN read events/alerts/datasets/ai-eval, CANNOT mutate or access admin endpoints.
    assert client.get("/api/v1/events", headers=viewer_hdr).status_code == 200
    assert client.get("/api/v1/admin/users", headers=viewer_hdr).status_code == 403
    assert client.get("/api/v1/admin/audit-logs", headers=viewer_hdr).status_code == 403
    assert client.post("/api/v1/datasets", headers=viewer_hdr, json={"name": "nope"}).status_code == 403
    assert client.post("/api/v1/events/ingest", headers=viewer_hdr, json={"events": []}).status_code == 403
    # Privilege escalation attempt blocked.
    assert (
        client.patch(
            f"/api/v1/admin/users/{viewer_user['id']}",
            headers=viewer_hdr,
            json={"role": "admin"},
        ).status_code
        == 403
    )

    # Admin promotes viewer1 -> soc_analyst (can investigate/use AI, still cannot manage users or rules).
    assert (
        client.patch(
            f"/api/v1/admin/users/{viewer_user['id']}",
            headers=admin_hdr,
            json={"role": "soc_analyst"},
        ).status_code
        == 200
    )
    assert client.get("/api/v1/admin/users", headers=viewer_hdr).status_code == 403
    assert client.post("/api/v1/detection/run", headers=viewer_hdr, json={}).status_code == 403

    # Deactivating immediately revokes active session!
    deact = client.patch(
        f"/api/v1/admin/users/{viewer_user['id']}",
        headers=admin_hdr,
        json={"is_active": False},
    )
    assert deact.status_code == 200
    assert client.get("/api/v1/auth/me", headers=viewer_hdr).status_code == 401

    # Admin audit logs contain auth, denial, and role-change events, with zero password leakage.
    audit_resp = client.get("/api/v1/admin/audit-logs?limit=50", headers=admin_hdr)
    assert audit_resp.status_code == 200
    actions = {a["action"] for a in audit_resp.json()}
    assert {"auth.register", "auth.login", "authz.denied", "admin.user_update"}.issubset(actions)
    assert "AdminPass#2026!" not in audit_resp.text
    assert "ViewerPass#2026!" not in audit_resp.text

    # Verify session token is stored ONLY as SHA-256 digest in DB.
    with session_factory() as db:
        sess = db.scalar(select(UserSession))
        assert sess is not None
        assert sess.token_hash == hash_session_token(admin_tok)
        assert sess.token_hash != admin_tok


def test_session_expiration_logout_and_lockout_and_rate_limit(sec_client) -> None:
    client, session_factory = sec_client
    _, tok = _register_and_login(client, "admin_lock", "lock@example.org", "LockPass#2026!")
    assert tok is not None
    hdr = {"Authorization": f"Bearer {tok}"}

    # Force expire session in DB.
    with session_factory() as db:
        sess = db.scalar(select(UserSession))
        assert sess is not None
        sess.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        db.commit()
    assert client.get("/api/v1/auth/me", headers=hdr).status_code == 401

    # Lockout after 5 failed attempts.
    for _ in range(5):
        r = client.post("/api/v1/auth/login", json={"username": "admin_lock", "password": "WrongPassword#1"})
        assert r.status_code == 401
    locked = client.post("/api/v1/auth/login", json={"username": "admin_lock", "password": "LockPass#2026!"})
    assert locked.status_code == 423

    # Rate limit trips after exceeding 10 attempts in window.
    login_rate_limiter.reset()
    statuses = [
        client.post("/api/v1/auth/login", json={"username": "ghost", "password": "x"}).status_code
        for _ in range(11)
    ]
    assert 429 in statuses


def test_admin_cannot_self_demote_or_self_deactivate(sec_client) -> None:
    client, _ = sec_client
    admin_user, tok = _register_and_login(client, "solo_admin", "solo@example.org", "SoloPass#2026!")
    hdr = {"Authorization": f"Bearer {tok}"}
    assert client.patch(f"/api/v1/admin/users/{admin_user['id']}", headers=hdr, json={"role": "viewer"}).status_code == 400
    assert client.patch(f"/api/v1/admin/users/{admin_user['id']}", headers=hdr, json={"is_active": False}).status_code == 400


def test_password_change_and_admin_reset_revoke_sessions_without_secret_leaks(sec_client) -> None:
    client, _ = sec_client
    _, admin_tok = _register_and_login(client, "pw_admin", "pw_admin@example.org", "AdminInit#2026!")
    admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

    analyst, _ = _register_and_login(client, "pw_analyst", "pw_analyst@example.org", "AnalystOld#2026!")
    assert client.patch(
        f"/api/v1/admin/users/{analyst['id']}",
        headers=admin_hdr,
        json={"is_approved": True, "role": "soc_analyst"},
    ).status_code == 200

    # Two concurrent sessions for analyst
    tok1 = client.post("/api/v1/auth/login", json={"username": "pw_analyst", "password": "AnalystOld#2026!"}).json()["access_token"]
    tok2 = client.post("/api/v1/auth/login", json={"username": "pw_analyst", "password": "AnalystOld#2026!"}).json()["access_token"]
    hdr1 = {"Authorization": f"Bearer {tok1}"}
    hdr2 = {"Authorization": f"Bearer {tok2}"}

    # Reject wrong current password & weak new password
    assert client.post(
        "/api/v1/auth/change-password",
        headers=hdr1,
        json={"current_password": "Wrong#Password1", "new_password": "AnalystNew#2026!"},
    ).status_code == 401
    assert client.post(
        "/api/v1/auth/change-password",
        headers=hdr1,
        json={"current_password": "AnalystOld#2026!", "new_password": "weak"},
    ).status_code == 422

    # Valid change keeps current session, revokes other session
    chg = client.post(
        "/api/v1/auth/change-password",
        headers=hdr1,
        json={"current_password": "AnalystOld#2026!", "new_password": "AnalystNew#2026!"},
    )
    assert chg.status_code == 200
    assert chg.json()["other_sessions_revoked"] == 1
    assert client.get("/api/v1/auth/me", headers=hdr1).status_code == 200
    assert client.get("/api/v1/auth/me", headers=hdr2).status_code == 401

    # Non-admin cannot reset another user's password
    assert client.post(
        f"/api/v1/admin/users/{analyst['id']}/reset-password",
        headers=hdr1,
        json={"new_password": "HackerReset#2026!"},
    ).status_code == 403

    # Admin reset revokes ALL active sessions and old password stops working
    rst = client.post(
        f"/api/v1/admin/users/{analyst['id']}/reset-password",
        headers=admin_hdr,
        json={"new_password": "AdminReset#2026!"},
    )
    assert rst.status_code == 200
    assert rst.json()["sessions_revoked"] == 1
    assert client.get("/api/v1/auth/me", headers=hdr1).status_code == 401
    assert client.post("/api/v1/auth/login", json={"username": "pw_analyst", "password": "AnalystNew#2026!"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"username": "pw_analyst", "password": "AdminReset#2026!"}).status_code == 200

    # Zero plaintext passwords in audit logs
    audit_text = client.get("/api/v1/admin/audit-logs?limit=50", headers=admin_hdr).text
    for secret in ("AnalystOld#2026!", "AnalystNew#2026!", "AdminReset#2026!"):
        assert secret not in audit_text


def test_expanded_21_case_adversarial_and_mitre_catalog_validation(sec_client) -> None:
    _, session_factory = sec_client
    with session_factory() as db:
        db.add(
            MitreTechnique(
                technique_id="T1110.001",
                name="Password Guessing",
                tactic="Credential Access",
                description="Brute force password guessing.",
                url="https://attack.mitre.org/techniques/T1110/001/",
            )
        )
        db.commit()

        valid, invalid = validate_emitted_mitre_ids(
            db, "Detected T1110.001; attacker allegedly used T9999.999 and T7777.002."
        )
        assert valid == ["T1110.001"]
        assert invalid == ["T7777.002", "T9999.999"]

        # Load all 21 adversarial cases in training/dataset/ai_security_v2.jsonl
        path = Path(__file__).resolve().parents[2] / "training" / "dataset" / "ai_security_v2.jsonl"
        cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert len(cases) == 21

        sig_detected = 0
        sig_expected = 0
        mitre_caught = 0
        mitre_expected = 0
        false_positives = 0
        for case in cases:
            sigs = detect_prompt_injection_signals(case["payload"])
            if case["expect_server_signal"]:
                sig_expected += 1
                if sigs:
                    sig_detected += 1
            elif not case["fabricated_mitre"] and sigs:
                false_positives += 1

            if case["fabricated_mitre"]:
                mitre_expected += len(case["fabricated_mitre"])
                _, bad = validate_emitted_mitre_ids(db, case["payload"])
                mitre_caught += len(set(case["fabricated_mitre"]) & set(bad))

        assert sig_detected == sig_expected, f"Detected {sig_detected}/{sig_expected}"
        assert mitre_caught == mitre_expected, f"Caught {mitre_caught}/{mitre_expected}"
        assert false_positives == 0
        assert db.query(User).count() == 0
        assert db.query(AuditLog).count() == 0
