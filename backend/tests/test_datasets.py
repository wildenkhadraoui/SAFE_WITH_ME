"""Automated tests for Phase 6 Cybersecurity Dataset Engineering & Detection Evaluation."""

from __future__ import annotations

import json
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.database.base import Base
from app.database.session import get_db
from app.datasets.taxonomy import map_original_label, sanitize_csv_cell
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
def dataset_client() -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_user] = lambda: _UNIT_TEST_ADMIN
    with TestClient(app) as client:
        yield client, TestingSessionLocal


def test_label_taxonomy_and_formula_sanitization() -> None:
    assert map_original_label("Normal") == ("Normal", "benign")
    assert map_original_label("Reconnaissance") == ("Reconnaissance", "suspicious")
    assert map_original_label("Exploits") == ("Exploits", "malicious")
    assert map_original_label("YES") == ("YES", "unknown")
    assert map_original_label("NO") == ("NO", "unknown")
    assert map_original_label(None, binary_label="1") == ("1", "malicious")
    assert map_original_label(None, binary_label=None) == (None, "unknown")

    # CWE-1236 CSV formula injection prevention
    assert sanitize_csv_cell("=CMD|' /C calc'!A0").startswith("'")
    assert sanitize_csv_cell("+1+1").startswith("'")
    assert sanitize_csv_cell("-2+3").startswith("'")
    assert sanitize_csv_cell("@SUM(A1:A2)").startswith("'")
    assert sanitize_csv_cell("benign") == "benign"


def test_catalog_endpoint_returns_verified_and_unverified_entries(dataset_client) -> None:
    client, _ = dataset_client
    resp = client.get("/api/v1/datasets/catalog")
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) >= 5
    statuses = {item["verification_status"] for item in items}
    assert "VERIFIED" in statuses
    assert "UNVERIFIED" in statuses


def test_register_list_get_delete_lifecycle(dataset_client) -> None:
    client, _ = dataset_client
    create_resp = client.post(
        "/api/v1/datasets",
        json={
            "name": "Unit Test Dataset",
            "version": "1.0",
            "source_kind": "synthetic",
            "original_publisher": "SAFE_WITH_ME Tests",
            "license_name": "MIT",
            "verification_status": "UNVERIFIED",
        },
    )
    assert create_resp.status_code == 201
    ds_id = create_resp.json()["id"]

    list_resp = client.get("/api/v1/datasets?source_kind=synthetic")
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1

    get_resp = client.get(f"/api/v1/datasets/{ds_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["name"] == "Unit Test Dataset"

    del_resp = client.delete(f"/api/v1/datasets/{ds_id}")
    assert del_resp.status_code == 204
    assert client.get(f"/api/v1/datasets/{ds_id}").status_code == 404


def test_csv_import_dedup_quality_split_eval_and_safe_export(dataset_client) -> None:
    client, _ = dataset_client
    csv_bytes = (
        "\ufefftimestamp,source_ip,dest_ip,event_category,description,attack_cat,label\n"
        "2026-12-01T10:00:00Z,198.51.100.1,10.0.0.1,ssh_auth_failure,Failed password for root,SSH-Patator,1\n"
        "2026-12-01T10:00:00Z,198.51.100.1,10.0.0.1,ssh_auth_failure,Failed password for root,SSH-Patator,1\n"
        "2026-12-01T10:01:00Z,198.51.100.2,10.0.0.2,suspicious_powershell,powershell -enc ABCD,Exploits,1\n"
        "2026-12-01T10:02:00Z,10.0.0.5,10.0.0.6,normal_flow,Routine DNS query,Normal,0\n"
        "2026-12-01T10:03:00Z,10.0.0.7,10.0.0.8,normal_flow,=CMD|' /C calc'!A0,Normal,0\n"
        "2026-12-01T10:04:00Z,198.51.100.3,10.0.0.9,ssh_auth_failure,Invalid user admin,SSH-Patator,1\n"
        "2026-12-01T10:05:00Z,10.0.0.9,10.0.0.10,normal_flow,HTTP GET index.html,Normal,0\n"
    ).encode("utf-8")

    resp = client.post(
        "/api/v1/datasets/import",
        files={"file": ("../evil/sample_bench.csv", csv_bytes, "text/csv")},
        data={
            "name": "Sample Verified Benchmark",
            "source_kind": "public_benchmark",
            "verification_status": "VERIFIED",
            "original_publisher": "Test Lab",
            "license_name": "CC-BY-4.0",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    ds = body["dataset"]
    ds_id = ds["id"]
    assert ds["filename"] == "sample_bench.csv"  # path traversal stripped
    assert "timestamp" in ds["feature_schema"]  # UTF-8 BOM stripped cleanly
    assert ds["valid_record_count"] == 6
    assert ds["duplicate_record_count"] == 1
    assert ds["rejected_record_count"] == 0

    quality = client.get(f"/api/v1/datasets/{ds_id}/quality")
    assert quality.status_code == 200
    q = quality.json()
    assert q["normalized_label_distribution"]["malicious"] == 3
    assert q["normalized_label_distribution"]["benign"] == 3
    assert q["timestamp_coverage"]["present"] == 6

    stats = client.get(f"/api/v1/datasets/{ds_id}/statistics")
    assert stats.status_code == 200
    assert stats.json()["stored_records"] == 6

    split_resp = client.post(
        f"/api/v1/datasets/{ds_id}/split",
        json={"train_ratio": 0.7, "val_ratio": 0.15, "test_ratio": 0.15, "seed": 42, "prefer_temporal": True},
    )
    assert split_resp.status_code == 200
    split_meta = split_resp.json()
    assert split_meta["strategy"] == "temporal_chronological"
    assert split_meta["cross_split_duplicate_hashes"] == 0

    eval_resp = client.post(f"/api/v1/datasets/{ds_id}/evaluate", json={"split": "test"})
    assert eval_resp.status_code == 200
    ev = eval_resp.json()
    assert ev["is_primary_eligible"] is True
    assert ev["records_evaluated"] == split_meta["counts"]["test"]
    cm = ev["confusion_matrix"]
    assert cm["tp"] + cm["fp"] + cm["tn"] + cm["fn"] == ev["records_evaluated"]

    history = client.get(f"/api/v1/datasets/{ds_id}/evaluation")
    assert history.status_code == 200
    assert len(history.json()) == 1

    ai_resp = client.get(f"/api/v1/datasets/{ds_id}/ai-examples?split=all&limit=10")
    assert ai_resp.status_code == 200
    assert ai_resp.json()["total"] == 6

    export_csv = client.get(f"/api/v1/datasets/{ds_id}/export?format=csv&include_records=true")
    assert export_csv.status_code == 200
    assert "'=CMD|' /C calc'!A0" in export_csv.text

    export_json = client.get(f"/api/v1/datasets/{ds_id}/export?format=json&include_records=true")
    assert export_json.status_code == 200
    parsed = json.loads(export_json.text)
    assert parsed["latest_evaluation"]["id"] == ev["id"]


def test_json_jsonl_txt_imports_and_unverified_gating(dataset_client) -> None:
    client, _ = dataset_client

    jsonl = (
        b'{"event_category": "ids_alert", "description": "malicious beacon", "label": "malicious"}\n'
        b"{not valid json}\n"
        b'{"event_category": "flow", "description": "normal", "label": "benign"}\n'
    )
    r1 = client.post(
        "/api/v1/datasets/import",
        files={"file": ("alerts.jsonl", jsonl, "application/jsonl")},
        data={"source_kind": "public_benchmark", "verification_status": "UNVERIFIED"},
    )
    assert r1.status_code == 201
    ds1 = r1.json()["dataset"]
    assert ds1["valid_record_count"] == 2
    assert ds1["rejected_record_count"] == 1
    assert ds1["import_status"] == "partial"

    ev = client.post(f"/api/v1/datasets/{ds1['id']}/evaluate", json={"split": "all"}).json()
    assert ev["is_primary_eligible"] is False
    assert any("UNVERIFIED" in lim for lim in ev["limitations"])

    json_bytes = json.dumps([{"description": "ok", "label": "benign"}]).encode("utf-8")
    r2 = client.post(
        "/api/v1/datasets/import",
        files={"file": ("ok.json", json_bytes, "application/json")},
        data={"source_kind": "synthetic", "verification_status": "UNVERIFIED"},
    )
    assert r2.status_code == 201
    assert r2.json()["dataset"]["valid_record_count"] == 1

    txt_bytes = b"line one\nline two\n"
    r3 = client.post(
        "/api/v1/datasets/import",
        files={"file": ("notes.txt", txt_bytes, "text/plain")},
        data={"source_kind": "synthetic", "verification_status": "UNVERIFIED"},
    )
    assert r3.status_code == 201
    assert r3.json()["dataset"]["valid_record_count"] == 2


def test_invalid_file_type_and_oversized_upload_rejected(dataset_client, monkeypatch) -> None:
    client, _ = dataset_client

    bad_ext = client.post(
        "/api/v1/datasets/import",
        files={"file": ("payload.exe", b"MZ", "application/octet-stream")},
    )
    assert bad_ext.status_code == 422

    bad_kind = client.post(
        "/api/v1/datasets/import",
        files={"file": ("a.csv", b"a,b\n1,2\n", "text/csv")},
        data={"source_kind": "invalid_origin"},
    )
    assert bad_kind.status_code == 422

    class _TinySettings:
        dataset_max_upload_mb = 1
        ai_optional_api_key = ""

    monkeypatch.setattr("app.api.datasets.get_settings", lambda: _TinySettings())
    oversized = b"x" * (1024 * 1024 + 10)
    big_resp = client.post(
        "/api/v1/datasets/import",
        files={"file": ("big.csv", oversized, "text/csv")},
    )
    assert big_resp.status_code == 413


def test_stratified_sampling_preserves_class_distribution(dataset_client) -> None:
    client, _ = dataset_client
    rows = ["dur,proto,attack_cat,label"]
    for i in range(60):
        rows.append(f"0.{i},tcp,Normal,0")
    for i in range(30):
        rows.append(f"1.{i},tcp,Exploits,1")
    for i in range(10):
        rows.append(f"2.{i},udp,DoS,1")
    csv_bytes = "\n".join(rows).encode("utf-8")

    resp = client.post(
        "/api/v1/datasets/import",
        files={"file": ("unsw_mini.csv", csv_bytes, "text/csv")},
        data={
            "name": "Mini UNSW Stratified",
            "source_kind": "public_benchmark",
            "verification_status": "VERIFIED",
            "max_records": "20",
            "sampling_strategy": "stratified",
            "sampling_seed": "42",
        },
    )
    assert resp.status_code == 201
    report = resp.json()["import_report"]
    assert report["sampling_strategy"] == "stratified"
    assert report["total_records_seen"] == 100
    assert report["imported_records"] == 20
    assert report["sampled_label_distribution"] == {"Normal": 12, "Exploits": 6, "DoS": 2}

    ds_id = resp.json()["dataset"]["id"]
    ev = client.post(f"/api/v1/datasets/{ds_id}/evaluate", json={"split": "all"}).json()
    assert ev["is_primary_eligible"] is False
    assert ev["records_evaluated"] == 0
    assert ev["precision"] is None
    assert ev["recall"] is None
    assert all(r["status"] == "NOT_APPLICABLE" for r in ev["per_rule_results"])
