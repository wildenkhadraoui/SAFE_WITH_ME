"""Safe multi-format dataset importer, validator, normalizer, and provenance tracker."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import random
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.datasets.taxonomy import map_original_label
from app.integrations.normalizer import parse_timestamp, safe_int, validate_ip
from app.models.datasets import DatasetRecord, DatasetRegistry
from app.models.foundation import AuditLog

SUPPORTED_DATASET_FORMATS = {".csv": "csv", ".json": "json", ".jsonl": "jsonl", ".txt": "txt"}


def sanitize_dataset_filename(filename: str) -> str:
    base = Path(filename.replace("\\", "/")).name
    cleaned = re.sub(r"[^A-Za-z0-9._\- ]+", "_", base).strip(" ._")
    if not cleaned:
        raise ValueError("Invalid dataset filename.")
    return cleaned[:200]


def validate_dataset_file(filename: str, size_bytes: int, max_upload_mb: int) -> tuple[str, str]:
    safe_name = sanitize_dataset_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in SUPPORTED_DATASET_FORMATS:
        allowed = ", ".join(sorted(SUPPORTED_DATASET_FORMATS))
        raise ValueError(f"Unsupported dataset format '{ext}'. Allowed: {allowed}.")
    if size_bytes <= 0:
        raise ValueError("Dataset file is empty.")
    if size_bytes > max_upload_mb * 1024 * 1024:
        raise ValueError(f"Dataset file exceeds maximum allowed size ({max_upload_mb} MB).")
    return safe_name, SUPPORTED_DATASET_FORMATS[ext]


def _pick(rec: dict[str, Any], *candidates: str) -> Any:
    lowered = {str(k).strip().lower(): v for k, v in rec.items()}
    for key in candidates:
        lk = key.lower()
        if lk in lowered and lowered[lk] not in (None, ""):
            return lowered[lk]
    return None


def _compute_record_hash(rec: dict[str, Any]) -> str:
    canonical = json.dumps(rec, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _normalize_record(
    raw: dict[str, Any],
    *,
    source_kind: str,
    default_source: str,
    label_map: dict[str, str] | None = None,
) -> tuple[dict[str, Any], datetime | None, str | None, str, str]:
    """
    Map arbitrary benchmark CSV/JSON/JSONL record into SAFE_WITH_ME's normalized
    event schema while preserving original fields and distinguishing label provenance.
    """
    # Extract label (supporting UNSW-NB15, CICIDS2017/2018, LogTriage, Suricata, custom).
    raw_label = _pick(raw, "attack_cat", "label", "class", "category", "verdict", "classification")
    bin_label = _pick(raw, "label", "is_malicious", "target", "truth")
    # Avoid treating text attack_cat as binary when raw_label already came from `label`.
    if raw_label is not None and str(raw_label) == str(bin_label):
        bin_label = None

    # For LogTriage manifest.csv, `category` is the attack category and `label` is malicious/benign.
    if _pick(raw, "attack_cat") is None and _pick(raw, "label") is not None:
        raw_label = _pick(raw, "label")

    orig_label, norm_label = map_original_label(
        raw_label, binary_label=bin_label, custom_map=label_map
    )
    if source_kind == "synthetic":
        label_source = "synthetic"
    elif norm_label != "unknown":
        label_source = "original_mapped"
    else:
        label_source = "unknown"

    raw_ts = _pick(raw, "timestamp", "time", "datetime", "stime", "flow_start", "start")
    ts: datetime | None = None
    if raw_ts is not None:
        try:
            ts = parse_timestamp(raw_ts)
        except ValueError:
            ts = None

    src_ip = validate_ip(_pick(raw, "src_ip", "srcip", "source ip", "ip_src", "saddr"))
    dst_ip = validate_ip(_pick(raw, "dest_ip", "dstip", "destination ip", "ip_dst", "daddr"))
    src_port = safe_int(_pick(raw, "src_port", "sport", "source port"), 0, 65535)
    dst_port = safe_int(_pick(raw, "dest_port", "dport", "dsport", "destination port"), 0, 65535)
    proto = _pick(raw, "proto", "protocol")
    hostname = _pick(raw, "host", "hostname", "computer", "agent_name")
    username = _pick(raw, "username", "user", "srcuser")
    process_name = _pick(raw, "process_name", "process", "image", "program")

    # Build a grounded description & event_category from available fields.
    alert_obj = raw.get("alert") if isinstance(raw.get("alert"), dict) else {}
    sig = alert_obj.get("signature") or _pick(raw, "signature", "description", "message", "summary", "text", "line")
    event_cat = str(
        _pick(raw, "event_category", "event_type", "service", "attack_cat", "category") or "network_flow"
    ).strip().lower()[:80]

    # Map known attack_cat strings so detection rules evaluate authentically on real fields.
    label_low = (orig_label or "").lower()
    if "ssh" in label_low and ("brute" in label_low or "patator" in label_low):
        event_cat = "ssh_auth_failure"
    elif "powershell" in label_low:
        event_cat = "suspicious_powershell"
    elif "scan" in label_low or "recon" in label_low:
        event_cat = "ids_alert"

    if sig:
        description = str(sig)
    else:
        service = _pick(raw, "service")
        state = _pick(raw, "state")
        parts = [f"Dataset flow ({default_source})"]
        if proto:
            parts.append(f"proto={proto}")
        if service and str(service) != "-":
            parts.append(f"service={service}")
        if state:
            parts.append(f"state={state}")
        if src_ip:
            parts.append(f"src={src_ip}")
        if dst_ip:
            parts.append(f"dst={dst_ip}")
        if orig_label:
            parts.append(f"label={orig_label}")
        description = " ".join(parts)

    if norm_label == "malicious":
        severity, sev_score = "high", 75
    elif norm_label == "suspicious":
        severity, sev_score = "medium", 50
    else:
        severity, sev_score = "info", 10

    normalized_event: dict[str, Any] = {
        "timestamp": ts.isoformat() if ts else None,
        "source_system": default_source,
        "hostname": str(hostname) if hostname else None,
        "source_ip": src_ip,
        "destination_ip": dst_ip,
        "source_port": src_port,
        "destination_port": dst_port,
        "protocol": str(proto).upper() if proto else None,
        "username": str(username) if username else None,
        "process_name": str(process_name) if process_name else None,
        "event_category": event_cat,
        "description": description,
        "severity": severity,
        "severity_score": sev_score,
        "data_origin": source_kind,
        "is_synthetic": source_kind == "synthetic",
    }
    return normalized_event, ts, orig_label, norm_label, label_source


def _iter_raw_records(file_format: str, data: bytes) -> tuple[list[dict[str, Any]], list[str]]:
    text = data.decode("utf-8-sig", errors="replace")
    errors: list[str] = []
    records: list[dict[str, Any]] = []

    if file_format == "csv":
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames:
            raise ValueError("CSV file has no header row.")
        for idx, row in enumerate(reader):
            if not any(v not in (None, "") for v in row.values()):
                errors.append(f"Row {idx + 1}: empty row")
                continue
            records.append({str(k).strip(): v for k, v in row.items() if k is not None})
    elif file_format == "json":
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            records = [parsed]
        elif isinstance(parsed, list):
            for idx, item in enumerate(parsed):
                if isinstance(item, dict):
                    records.append(item)
                else:
                    errors.append(f"Item {idx}: expected JSON object")
        else:
            raise ValueError("JSON root must be an object or array of objects.")
    elif file_format == "jsonl":
        for idx, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                obj = json.loads(stripped)
                if isinstance(obj, dict):
                    records.append(obj)
                else:
                    errors.append(f"Line {idx}: expected JSON object")
            except json.JSONDecodeError as exc:
                errors.append(f"Line {idx}: malformed JSON ({exc.msg})")
    elif file_format == "txt":
        for idx, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if not stripped:
                continue
            records.append({"line": stripped, "description": stripped, "row_num": idx})
    else:
        raise ValueError(f"Unsupported format: {file_format}")

    return records, errors


def _extract_raw_stratum(raw: dict[str, Any]) -> str:
    """Return original label stratum string for balanced stratified sampling."""
    val = _pick(raw, "attack_cat", "label", "class", "category", "verdict", "classification")
    return str(val).strip() if val is not None and str(val).strip() else "(missing)"


def _stratified_sample_records(
    raw_records: list[dict[str, Any]],
    *,
    max_records: int,
    seed: int,
) -> tuple[list[dict[str, Any]], dict[str, int], dict[str, int]]:
    """
    Deterministically sample `max_records` preserving original class proportions.
    Guarantees at least 1 record per observed stratum when max_records permits.
    Returns (sampled_records, full_population_dist, sampled_dist).
    """
    buckets: dict[str, list[dict[str, Any]]] = {}
    for rec in raw_records:
        stratum = _extract_raw_stratum(rec)
        buckets.setdefault(stratum, []).append(rec)

    full_dist = {k: len(v) for k, v in sorted(buckets.items(), key=lambda kv: (-len(kv[1]), kv[0]))}
    total = len(raw_records)
    rng = random.Random(seed)

    # Proportional quota with minimum 1 per class if budget allows.
    quotas: dict[str, int] = {}
    remainders: list[tuple[float, str]] = []
    for k, items in buckets.items():
        exact = (len(items) / total) * max_records
        base = int(exact)
        if base == 0 and len(buckets) <= max_records:
            base = 1
        base = min(base, len(items))
        quotas[k] = base
        remainders.append((exact - int(exact), k))

    # Adjust quotas down or up to match exact max_records budget.
    assigned = sum(quotas.values())
    if assigned < max_records:
        for _, k in sorted(remainders, reverse=True):
            if assigned >= max_records:
                break
            if quotas[k] < len(buckets[k]):
                quotas[k] += 1
                assigned += 1
    elif assigned > max_records:
        for k, _ in sorted(quotas.items(), key=lambda kv: -kv[1]):
            while assigned > max_records and quotas[k] > 1:
                quotas[k] -= 1
                assigned -= 1

    sampled: list[dict[str, Any]] = []
    sampled_dist: dict[str, int] = {}
    for k, items in buckets.items():
        pool = list(items)
        rng.shuffle(pool)
        chosen = pool[: quotas[k]]
        sampled.extend(chosen)
        sampled_dist[k] = len(chosen)

    rng.shuffle(sampled)
    return sampled, full_dist, dict(sorted(sampled_dist.items(), key=lambda kv: (-kv[1], kv[0])))


def import_dataset_bytes(
    db: Session,
    *,
    dataset: DatasetRegistry,
    filename: str,
    data: bytes,
    max_upload_mb: int = 50,
    max_records: int = 5000,
    sampling_strategy: str = "stratified",
    sampling_seed: int = 42,
    label_map: dict[str, str] | None = None,
    actor: str = "dataset_importer",
) -> dict[str, Any]:
    """Safely parse, validate, deduplicate, normalize, and store dataset records."""
    safe_name, file_format = validate_dataset_file(filename, len(data), max_upload_mb)
    file_sha = hashlib.sha256(data).hexdigest()

    raw_records, parse_errors = _iter_raw_records(file_format, data)
    total_available = len(raw_records) + len(parse_errors)
    full_dist: dict[str, int] = {}
    sampled_dist: dict[str, int] = {}
    effective_strategy = sampling_strategy.strip().lower()
    if effective_strategy not in {"sequential", "stratified", "full"}:
        effective_strategy = "stratified"

    truncated = effective_strategy != "full" and len(raw_records) > max_records
    if truncated:
        if effective_strategy == "stratified":
            raw_records, full_dist, sampled_dist = _stratified_sample_records(
                raw_records, max_records=max_records, seed=sampling_seed
            )
        else:
            for rec in raw_records:
                s = _extract_raw_stratum(rec)
                full_dist[s] = full_dist.get(s, 0) + 1
            raw_records = raw_records[:max_records]
            for rec in raw_records:
                s = _extract_raw_stratum(rec)
                sampled_dist[s] = sampled_dist.get(s, 0) + 1
    else:
        for rec in raw_records:
            s = _extract_raw_stratum(rec)
            full_dist[s] = full_dist.get(s, 0) + 1
        sampled_dist = dict(full_dist)

    schema_keys: list[str] = []
    if raw_records:
        schema_keys = list(dict.fromkeys(str(k) for r in raw_records[:50] for k in r.keys()))[:120]

    existing_hashes = set(
        db.scalars(
            select(DatasetRecord.record_hash).where(DatasetRecord.dataset_id == dataset.id)
        ).all()
    )
    missing_counts: Counter[str] = Counter()
    imported = 0
    duplicates = 0
    rejected = len(parse_errors)
    errors = list(parse_errors[:50])

    default_source = (
        "suricata"
        if "suricata" in safe_name.lower() or "ctu" in safe_name.lower()
        else "dataset_benchmark"
    )

    to_insert: list[DatasetRecord] = []
    for idx, raw in enumerate(raw_records):
        rec_hash = _compute_record_hash(raw)
        if rec_hash in existing_hashes:
            duplicates += 1
            continue
        existing_hashes.add(rec_hash)

        for key in schema_keys:
            if raw.get(key) in (None, ""):
                missing_counts[key] += 1

        try:
            norm_event, ts, orig_label, norm_label, label_src = _normalize_record(
                raw,
                source_kind=dataset.source_kind,
                default_source=default_source,
                label_map=label_map,
            )
            to_insert.append(
                DatasetRecord(
                    dataset_id=dataset.id,
                    record_hash=rec_hash,
                    row_index=idx,
                    timestamp=ts,
                    original_label=orig_label,
                    normalized_label=norm_label,
                    label_source=label_src,
                    split="unassigned",
                    normalized_event=norm_event,
                    original_fields=raw,
                )
            )
            imported += 1
        except Exception as exc:  # noqa: BLE001
            rejected += 1
            if len(errors) < 50:
                errors.append(f"Record {idx}: {exc}")

    if to_insert:
        db.bulk_save_objects(to_insert)

    dataset.filename = safe_name
    dataset.file_format = file_format
    dataset.file_sha256 = file_sha
    dataset.file_size_bytes = len(data)
    dataset.feature_schema = schema_keys
    dataset.record_count = int(total_available)
    dataset.valid_record_count = int(dataset.valid_record_count + imported)
    dataset.rejected_record_count = int(rejected)
    dataset.duplicate_record_count = int(duplicates)
    dataset.import_status = "imported" if (imported > 0 and rejected == 0) else ("partial" if imported > 0 else "failed")
    dataset.validation_status = "valid" if (rejected == 0 and duplicates == 0) else ("warnings" if imported > 0 else "invalid")
    dataset.imported_at = datetime.now(UTC)
    dataset.import_report = {
        "total_records_seen": total_available,
        "truncated_to_max_records": truncated,
        "sampling_strategy": effective_strategy if truncated else "full",
        "sampling_seed": sampling_seed if (truncated and effective_strategy == "stratified") else None,
        "max_records_cap": max_records if truncated else None,
        "full_population_label_distribution": full_dist,
        "sampled_label_distribution": sampled_dist,
        "imported_records": imported,
        "duplicate_records": duplicates,
        "rejected_records": rejected,
        "missing_field_counts": dict(missing_counts.most_common(30)),
        "validation_errors": errors,
        "file_sha256": file_sha,
    }

    db.add(
        AuditLog(
            actor=actor,
            action="dataset.import",
            resource_type="dataset_registry",
            resource_id=dataset.id,
            outcome="success" if imported > 0 else "error",
            details=(
                f"file={safe_name} imported={imported} duplicates={duplicates} "
                f"rejected={rejected} sha256={file_sha[:16]}"
            ),
        )
    )
    db.commit()
    db.refresh(dataset)
    return dataset.import_report
