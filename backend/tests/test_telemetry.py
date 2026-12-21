"""Comprehensive tests for Phase 2 parsers, deduplication, Wazuh client, and APIs."""

from __future__ import annotations

import json
from collections.abc import Generator

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.database.base import Base
from app.database.session import get_db
from app.integrations.linux import parse_linux_logs
from app.integrations.suricata import parse_suricata_eve
from app.integrations.wazuh import WazuhClient, map_wazuh_alert_to_event
from app.integrations.windows import parse_windows_events
from app.main import create_app
from app.models.auth import User
from app.security.deps import get_current_user

_UNIT_TEST_ADMIN = User(
    id="test-admin",
    username="test_admin",
    email="admin@test.local",
    password_hash="x",
    role="admin",
    is_active=True,
    is_approved=True,
)


@pytest.fixture()
def test_client() -> Generator[TestClient, None, None]:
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
    app.dependency_overrides[get_current_user] = lambda: _UNIT_TEST_ADMIN
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def test_suricata_eve_parser_ndjson_and_raw_preservation() -> None:
    ndjson = "\n".join(
        [
            json.dumps(
                {
                    "timestamp": "2026-12-20T10:00:00+0000",
                    "event_type": "alert",
                    "src_ip": "198.51.100.10",
                    "src_port": 44444,
                    "dest_ip": "10.0.0.5",
                    "dest_port": 22,
                    "proto": "tcp",
                    "alert": {
                        "signature_id": 2001219,
                        "signature": "ET SCAN Potential SSH Scan",
                        "category": "Attempted Information Leak",
                        "severity": 1,
                    },
                }
            ),
            json.dumps(
                {
                    "timestamp": "2026-12-20T10:01:00Z",
                    "event_type": "dns",
                    "src_ip": "10.0.0.5",
                    "dest_ip": "8.8.8.8",
                    "dns": {"type": "query", "rrname": "example.invalid"},
                }
            ),
        ]
    )
    events, errors = parse_suricata_eve(ndjson, default_hostname="sensor-01", data_origin="synthetic")
    assert errors == []
    assert len(events) == 2
    assert events[0].severity == "high"
    assert events[0].rule_id == "2001219"
    assert events[0].is_synthetic is True
    assert events[0].raw_event["alert"]["signature_id"] == 2001219
    assert events[1].event_category == "network_dns"


def test_windows_sysmon_suspicious_powershell_and_security_log() -> None:
    records = [
        {
            "EventID": 1,
            "Channel": "Microsoft-Windows-Sysmon/Operational",
            "Computer": "WKSTN-01",
            "UtcTime": "2026-12-20T10:05:00Z",
            "EventData": {
                "Image": "C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe",
                "CommandLine": "powershell.exe -EncodedCommand SQBFAFgA",
                "User": "CORP\\alice",
                "ProcessId": "9001",
            },
        },
        {
            "EventID": 4625,
            "Channel": "Security",
            "Computer": "DC-01",
            "TimeCreated": "2026-12-20T10:06:00Z",
            "EventData": {
                "TargetUserName": "Administrator",
                "IpAddress": "203.0.113.5",
                "IpPort": 50001,
            },
        },
    ]
    events, errors = parse_windows_events(records, data_origin="synthetic")
    assert errors == []
    assert len(events) == 2
    assert events[0].source_system == "sysmon"
    assert events[0].event_category == "suspicious_powershell"
    assert events[0].severity == "high"
    assert events[1].source_system == "windows_security"
    assert events[1].event_category == "authentication_failure"
    assert events[1].source_ip == "203.0.113.5"


def test_linux_auth_and_sudo_parser() -> None:
    log_text = "\n".join(
        [
            "2026-12-20T10:02:10+00:00 host-a sshd[101]: Failed password for invalid user admin from 198.51.100.9 port 51234 ssh2",
            "2026-12-20T10:02:15+00:00 host-a sshd[102]: Accepted publickey for bob from 10.0.0.2 port 51235 ssh2",
            "2026-12-20T10:03:00+00:00 host-a sudo[103]: bob : TTY=pts/0 ; COMMAND=/usr/bin/id",
            "not a valid syslog line",
        ]
    )
    events, errors = parse_linux_logs(log_text, data_origin="synthetic")
    assert len(events) == 3
    assert len(errors) == 1
    assert events[0].event_category == "ssh_auth_failure"
    assert events[0].source_ip == "198.51.100.9"
    assert events[1].event_category == "ssh_auth_success"
    assert events[2].event_category == "linux_sudo"


def test_wazuh_alert_mapping_and_mock_client() -> None:
    alert = {
        "timestamp": "2026-12-20T11:10:00.000+0000",
        "agent": {"id": "001", "name": "linux-01", "ip": "10.0.0.25"},
        "rule": {
            "id": "5712",
            "level": 10,
            "description": "sshd brute force",
            "groups": ["syslog", "sshd"],
            "mitre": {"id": ["T1110"], "tactic": ["Credential Access"], "technique": ["Brute Force"]},
        },
        "data": {"srcip": "198.51.100.44", "srcuser": "root"},
    }
    normalized = map_wazuh_alert_to_event(alert, data_origin="real")
    assert normalized.source_system == "wazuh"
    assert normalized.severity == "high"
    assert normalized.rule_id == "5712"
    assert normalized.mitre_info["ids"] == ["T1110"]
    assert normalized.is_synthetic is False

    # Ensure rule.groups semantics (e.g., sshd + authentication_failed) are not lost to groups[0]="syslog".
    ssh_fail_alert = {
        **alert,
        "rule": {**alert["rule"], "id": "5760", "groups": ["syslog", "sshd", "authentication_failed"]},
    }
    assert map_wazuh_alert_to_event(ssh_fail_alert, data_origin="real").event_category == "ssh_auth_failure"

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/security/user/authenticate":
            return httpx.Response(200, json={"data": {"token": "mock-jwt"}})
        if request.url.path == "/":
            return httpx.Response(200, json={"data": {"api_version": "4.9.0"}})
        if request.url.path == "/agents":
            return httpx.Response(
                200,
                json={"data": {"affected_items": [{"id": "001", "name": "linux-01", "status": "active"}]}},
            )
        return httpx.Response(404)

    client = WazuhClient(
        base_url="https://wazuh.local:55000",
        username="api_user",
        password="api_password",
        transport=httpx.MockTransport(handler),
    )
    res = client.check_health(enabled=True)
    assert res.reachable is True
    assert res.status == "connected"
    assert res.api_version == "4.9.0"
    assert res.agents_count == 1


def test_events_ingest_dedup_filter_search_pagination_and_detail(test_client: TestClient) -> None:
    suricata_payload = {
        "timestamp": "2026-12-20T11:00:00Z",
        "event_type": "alert",
        "src_ip": "198.51.100.44",
        "dest_ip": "10.0.10.25",
        "proto": "TCP",
        "alert": {"signature_id": 2001219, "signature": "SSH Scan Demo", "severity": 1},
    }
    first = test_client.post(
        "/api/v1/events/ingest/suricata",
        json={"payload": suricata_payload, "default_hostname": "sensor-a", "data_origin": "synthetic"},
    )
    assert first.status_code == 201
    assert first.json()["ingested"] == 1
    assert first.json()["duplicates_skipped"] == 0
    event_id = first.json()["event_ids"][0]

    # Re-ingest exact same event -> must deduplicate.
    dup = test_client.post(
        "/api/v1/events/ingest/suricata",
        json={"payload": suricata_payload, "default_hostname": "sensor-a", "data_origin": "synthetic"},
    )
    assert dup.status_code == 201
    assert dup.json()["ingested"] == 0
    assert dup.json()["duplicates_skipped"] == 1

    # Add a Linux real event to test filtering real vs synthetic.
    linux_resp = test_client.post(
        "/api/v1/events/ingest/linux",
        json={
            "payload": "2026-12-20T11:01:00+00:00 host-b sshd[20]: Accepted publickey for admin from 10.0.0.9 port 2222 ssh2",
            "data_origin": "real",
        },
    )
    assert linux_resp.status_code == 201
    assert linux_resp.json()["ingested"] == 1

    # Stats must distinguish real vs synthetic honestly.
    stats = test_client.get("/api/v1/events/stats")
    assert stats.status_code == 200
    assert stats.json()["total_events"] == 2
    assert stats.json()["real_events"] == 1
    assert stats.json()["synthetic_events"] == 1

    # Search & filter tests.
    filtered = test_client.get("/api/v1/events?severity=high&data_origin=synthetic&q=SSH%20Scan")
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["is_synthetic"] is True

    # Pagination test.
    page1 = test_client.get("/api/v1/events?page=1&page_size=1&sort_by=timestamp&sort_order=desc")
    assert page1.status_code == 200
    assert page1.json()["total"] == 2
    assert page1.json()["total_pages"] == 2
    assert len(page1.json()["items"]) == 1

    # Detail preserves raw event.
    detail = test_client.get(f"/api/v1/events/{event_id}")
    assert detail.status_code == 200
    assert detail.json()["raw_event"]["alert"]["signature_id"] == 2001219

    # Agents were automatically upserted.
    agents = test_client.get("/api/v1/agents")
    assert agents.status_code == 200
    hostnames = {a["hostname"] for a in agents.json()}
    assert {"sensor-a", "host-b"}.issubset(hostnames)


def test_wazuh_check_when_unconfigured(test_client: TestClient) -> None:
    resp = test_client.post("/api/v1/integrations/wazuh/check")
    assert resp.status_code == 200
    assert resp.json()["status"] == "not_configured"
    assert resp.json()["reachable"] is False
