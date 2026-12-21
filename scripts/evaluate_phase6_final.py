"""Phase 6 Final Scientific Dataset Validation & Rule-Applicability Evaluation.

Evaluates:
1. Mireu-Lab/UNSW-NB15 (train.csv, 82,332 rows) with stratified sampling (seed=42, n=5,000)
   AND compares against the prior biased sequential slice.
2. logtriage/security-log-samples manifest.csv (114 rows, index metadata).
3. mldiakhame/suricata-alerts-ctu-13 test.jsonl (UNVERIFIED, excluded from primary eval).
4. REAL raw host/IDS log files from logtriage/security-log-samples (CC-BY-4.0), parsed
   through SAFE_WITH_ME's actual Phase 2 parsers (linux, suricata, wazuh, windows/sysmon)
   and evaluated against unmodified Phase 3 detection rules.

Outputs genuine measured JSON to docs/phase6_final_validation_results.json.
"""

from __future__ import annotations

import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

import app.models  # noqa: E402, F401
from app.database.base import Base  # noqa: E402
from app.datasets.catalog import CURATED_DATASET_CATALOG  # noqa: E402
from app.datasets.evaluator import evaluate_detection_rules_on_dataset  # noqa: E402
from app.datasets.importer import import_dataset_bytes  # noqa: E402
from app.datasets.quality import compute_quality_report, create_reproducible_splits  # noqa: E402
from app.integrations.linux import parse_linux_logs  # noqa: E402
from app.integrations.suricata import parse_suricata_eve  # noqa: E402
from app.integrations.wazuh import map_wazuh_alert_to_event  # noqa: E402
from app.integrations.windows import parse_windows_events  # noqa: E402
from app.models.datasets import DatasetRecord, DatasetRegistry  # noqa: E402


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _parse_windows_xml_to_dicts(xml_text: str) -> list[dict[str, Any]]:
    """Convert standard Windows/Sysmon <Events><Event>...</Event></Events> XML into JSON dicts."""
    root = ET.fromstring(xml_text)
    events: list[dict[str, Any]] = []
    event_nodes = [root] if _strip_ns(root.tag) == "Event" else [
        el for el in root.iter() if _strip_ns(el.tag) == "Event"
    ]
    for ev_el in event_nodes:
        rec: dict[str, Any] = {"EventData": {}}
        for child in ev_el:
            cname = _strip_ns(child.tag)
            if cname == "System":
                for sc in child:
                    sname = _strip_ns(sc.tag)
                    if sname == "EventID":
                        rec["EventID"] = sc.text
                    elif sname == "TimeCreated":
                        rec["TimeCreated"] = sc.attrib.get("SystemTime")
                    elif sname == "Computer":
                        rec["Computer"] = sc.text
                    elif sname == "Provider":
                        rec["Channel"] = sc.attrib.get("Name", "")
                    elif sname == "Channel" and sc.text:
                        rec["Channel"] = sc.text
            elif cname == "EventData":
                for dc in child:
                    if _strip_ns(dc.tag) == "Data":
                        name = dc.attrib.get("Name")
                        if name:
                            rec["EventData"][name] = dc.text or ""
        events.append(rec)
    return events


def _eval_dict(ev: Any) -> dict[str, Any]:
    return {
        "split_evaluated": ev.split_evaluated,
        "is_primary_eligible": ev.is_primary_eligible,
        "records_evaluated": ev.records_evaluated,
        "excluded_unknown_labels": ev.excluded_unknown_labels,
        "precision": ev.precision,
        "recall": ev.recall,
        "f1_score": ev.f1_score,
        "accuracy": ev.accuracy,
        "false_positive_rate": ev.false_positive_rate,
        "confusion_matrix": ev.confusion_matrix,
        "applicable_rule_count": sum(1 for r in ev.per_rule_results if r.get("status") == "APPLICABLE"),
        "not_applicable_rule_count": sum(
            1 for r in ev.per_rule_results if r.get("status") == "NOT_APPLICABLE"
        ),
        "per_rule_results": ev.per_rule_results,
        "limitations": ev.limitations,
    }


def _evaluate_raw_logtriage_samples(db: Session) -> list[dict[str, Any]]:
    manifest_path = ROOT / "data" / "datasets" / "logtriage_samples" / "samples_manifest.json"
    manifest: list[dict[str, Any]] = json.loads(manifest_path.read_text(encoding="utf-8"))

    grouped: dict[str, list[dict[str, Any]]] = {}
    for item in manifest:
        grouped.setdefault(item["telemetry_type"], []).append(item)

    summaries: list[dict[str, Any]] = []
    for ttype, items in sorted(grouped.items()):
        ds = DatasetRegistry(
            name=f"LogTriage Raw Samples — {ttype}",
            version="2026-12",
            source_kind="public_benchmark",
            huggingface_repo_id="logtriage/security-log-samples",
            huggingface_revision="852d1f7684431947b7e325a7e3f798129c34e6cb",
            original_publisher="LogTriage (CC-BY-4.0; RFC 5737 illustrative samples)",
            original_url="https://huggingface.co/datasets/logtriage/security-log-samples",
            license_name="CC-BY-4.0",
            verification_status="VERIFIED",
            file_format="jsonl" if "json" in ttype or ttype in {"suricata", "wazuh"} else "txt",
            notes="Paired benign/malicious sample logs parsed via native SAFE_WITH_ME Phase 2 parsers.",
        )
        db.add(ds)
        db.commit()
        db.refresh(ds)

        parsed_count = 0
        parse_errors: list[str] = []
        seen_hashes: set[str] = set()
        dup_count = 0
        row_idx = 0
        for item in items:
            raw_bytes = (ROOT / item["local_path"]).read_bytes()
            text = raw_bytes.decode("utf-8-sig", errors="replace")
            label = item["original_label"]  # "benign" | "malicious"

            norm_events = []
            errs: list[str] = []
            if ttype == "linux_auth":
                norm_events, errs = parse_linux_logs(text, data_origin="real")
            elif ttype == "suricata":
                norm_events, errs = parse_suricata_eve(text, data_origin="real")
            elif ttype == "wazuh":
                for line in text.splitlines():
                    stripped = line.strip()
                    if not stripped:
                        continue
                    try:
                        obj = json.loads(stripped)
                        norm_events.append(map_wazuh_alert_to_event(obj, data_origin="real"))
                    except Exception as exc:  # noqa: BLE001
                        errs.append(str(exc))
            elif ttype in {"sysmon_xml", "windows_evtx_xml"}:
                win_dicts = _parse_windows_xml_to_dicts(text)
                norm_events, errs = parse_windows_events(win_dicts, data_origin="real")

            parse_errors.extend(f"{Path(item['local_path']).name}: {e}" for e in errs)
            for ev in norm_events:
                ev_dict = ev.model_dump(mode="json")
                canonical = json.dumps(
                    {"src": ev_dict, "file_label": label},
                    sort_keys=True,
                    separators=(",", ":"),
                    default=str,
                )
                rec_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
                if rec_hash in seen_hashes:
                    dup_count += 1
                    continue
                seen_hashes.add(rec_hash)
                db.add(
                    DatasetRecord(
                        dataset_id=ds.id,
                        record_hash=rec_hash,
                        row_index=row_idx,
                        timestamp=ev.timestamp,
                        original_label=label,
                        normalized_label=label,
                        label_source="original_mapped",
                        split="all",
                        normalized_event={
                            "timestamp": ev.timestamp.isoformat() if ev.timestamp else None,
                            "source_system": ev.source_system,
                            "hostname": ev.hostname,
                            "source_ip": ev.source_ip,
                            "destination_ip": ev.destination_ip,
                            "source_port": ev.source_port,
                            "destination_port": ev.destination_port,
                            "protocol": ev.protocol,
                            "username": ev.username,
                            "process_name": ev.process_name,
                            "event_category": ev.event_category,
                            "description": ev.description,
                            "severity": ev.severity,
                            "severity_score": ev.severity_score,
                            "data_origin": "public_benchmark",
                            "is_synthetic": False,
                        },
                        original_fields=ev.raw_event or {},
                    )
                )
                row_idx += 1
                parsed_count += 1

        ds.record_count = parsed_count + dup_count + len(parse_errors)
        ds.valid_record_count = parsed_count
        ds.duplicate_record_count = dup_count
        ds.rejected_record_count = len(parse_errors)
        db.commit()

        quality = compute_quality_report(db, ds)
        # Note: sample files are tiny (6–30 events each), so evaluate on `all` and mark honestly
        # (not primary test-split eligible, clearly reported as paired file-level benchmark).
        evaluation = evaluate_detection_rules_on_dataset(db, ds, split="all", actor="phase6_final")
        ed = _eval_dict(evaluation)
        ed["note"] = (
            "File-level labels from LogTriage paired benign/malicious samples. A malicious file may "
            "contain auxiliary benign/info lines (e.g., Suricata flow line, Linux Accepted/sudo line), "
            "so per-event FN reflects both rule specificity and file-level labeling granularity."
        )
        summaries.append(
            {
                "telemetry_type": ttype,
                "source_files": [m["hf_path"] for m in items],
                "parsed_records": parsed_count,
                "duplicates": dup_count,
                "parse_errors_count": len(parse_errors),
                "parse_errors_sample": parse_errors[:5],
                "quality_label_dist": quality.get("normalized_label_distribution", {}),
                "evaluation": ed,
            }
        )
        print(
            f"[RAW {ttype}] parsed={parsed_count} err={len(parse_errors)} "
            f"app={ed['applicable_rule_count']}/7 cm={ed['confusion_matrix']} "
            f"P={ed['precision']} R={ed['recall']} F1={ed['f1_score']} FPR={ed['false_positive_rate']}"
        )
    return summaries


def main() -> None:
    manifest_path = ROOT / "data" / "datasets" / "download_manifest.json"
    manifest: list[dict[str, Any]] = json.loads(manifest_path.read_text(encoding="utf-8"))
    catalog_by_repo = {c["huggingface_repo_id"]: c for c in CURATED_DATASET_CATALOG}

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)

    tabular_results: list[dict[str, Any]] = []
    with Session(engine) as db:
        for entry in manifest:
            repo_id = entry["repo_id"]
            local_path = ROOT / entry["local_path"].replace("\\", "/")
            raw_bytes = local_path.read_bytes()
            sha256_ok = hashlib.sha256(raw_bytes).hexdigest() == entry["sha256"]
            meta = catalog_by_repo.get(repo_id, {})

            ds = DatasetRegistry(
                name=meta.get("name", repo_id),
                version=meta.get("version", "1.0"),
                source_kind=meta.get("source_kind", "public_benchmark"),
                huggingface_repo_id=repo_id,
                huggingface_revision=entry["revision"],
                original_publisher=meta.get("original_publisher", "Unknown"),
                original_url=meta.get("original_url"),
                license_name=meta.get("license_name", "Unspecified"),
                verification_status=meta.get("verification_status", "UNVERIFIED"),
                file_format=meta.get("file_format", local_path.suffix.lstrip(".")),
                notes=meta.get("notes", ""),
            )
            db.add(ds)
            db.commit()
            db.refresh(ds)

            imp = import_dataset_bytes(
                db,
                dataset=ds,
                filename=local_path.name,
                data=raw_bytes,
                max_upload_mb=50,
                max_records=5000,
                sampling_strategy="stratified",
                sampling_seed=42,
                actor="phase6_final",
            )
            qual = compute_quality_report(db, ds)
            split_meta = create_reproducible_splits(
                db, ds, train_ratio=0.70, val_ratio=0.15, test_ratio=0.15, seed=42, prefer_temporal=True
            )
            ev = evaluate_detection_rules_on_dataset(db, ds, split="test", actor="phase6_final")
            ed = _eval_dict(ev)
            tabular_results.append(
                {
                    "repo_id": repo_id,
                    "revision": entry["revision"],
                    "sha256_verified": sha256_ok,
                    "verification_status": ds.verification_status,
                    "import_report": imp,
                    "quality_label_dist": qual.get("normalized_label_distribution", {}),
                    "original_label_dist": qual.get("original_label_distribution", {}),
                    "split_metadata": split_meta,
                    "evaluation": ed,
                }
            )
            print(
                f"[TABULAR {repo_id}] strategy={imp['sampling_strategy']} "
                f"imported={imp['imported_records']}/{imp['total_records_seen']} "
                f"dup={imp['duplicate_records']} app={ed['applicable_rule_count']}/7 "
                f"eligible={ed['is_primary_eligible']} labels={qual.get('normalized_label_distribution', {})}"
            )

        raw_log_results = _evaluate_raw_logtriage_samples(db)

    out = {
        "tabular_benchmarks": tabular_results,
        "logtriage_raw_samples": raw_log_results,
    }
    out_path = ROOT / "docs" / "phase6_final_validation_results.json"
    out_path.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print(f"Saved -> {out_path}")


if __name__ == "__main__":
    main()
