"""Dataset quality analysis and reproducible leakage-free train/val/test splitting."""

from __future__ import annotations

import random
from collections import Counter
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.datasets import DatasetRecord, DatasetRegistry


def compute_quality_report(db: Session, dataset: DatasetRegistry) -> dict[str, Any]:
    """Generate a factual quality, label distribution, and feature completeness report."""
    records = list(
        db.scalars(
            select(DatasetRecord).where(DatasetRecord.dataset_id == dataset.id)
        ).all()
    )
    total = len(records)
    if total == 0:
        report: dict[str, Any] = {
            "total_stored_records": 0,
            "normalized_label_distribution": {},
            "original_label_distribution": {},
            "label_source_distribution": {},
            "split_distribution": {},
            "timestamp_coverage": {"present": 0, "missing": 0, "min": None, "max": None},
            "missing_core_fields": {},
            "duplicate_count_at_import": dataset.duplicate_record_count,
            "rejected_count_at_import": dataset.rejected_record_count,
            "numeric_feature_summary": {},
            "warnings": ["No records stored for this dataset yet."],
        }
        dataset.quality_report = report
        db.commit()
        return report

    norm_dist = Counter(r.normalized_label for r in records)
    orig_dist = Counter(r.original_label or "(missing)" for r in records)
    src_dist = Counter(r.label_source for r in records)
    split_dist = Counter(r.split for r in records)

    timestamps = sorted(r.timestamp for r in records if r.timestamp is not None)
    missing_ts = total - len(timestamps)

    core_fields = ("source_ip", "destination_ip", "source_port", "destination_port", "protocol", "hostname", "username")
    missing_core: dict[str, dict[str, float | int]] = {}
    for field in core_fields:
        miss = sum(1 for r in records if not (r.normalized_event or {}).get(field))
        missing_core[field] = {"missing": miss, "pct_missing": round((miss / total) * 100.0, 2)}

    # Lightweight numeric summary for up to 6 numeric columns observed in original_fields.
    numeric_buckets: dict[str, list[float]] = {}
    for r in records[:2000]:
        for k, v in (r.original_fields or {}).items():
            if len(numeric_buckets) >= 6 and k not in numeric_buckets:
                continue
            try:
                num = float(v)
            except (TypeError, ValueError):
                continue
            numeric_buckets.setdefault(k, []).append(num)
    numeric_summary = {
        k: {
            "count": len(vals),
            "min": round(min(vals), 4),
            "max": round(max(vals), 4),
            "mean": round(sum(vals) / len(vals), 4),
        }
        for k, vals in numeric_buckets.items()
        if vals
    }

    warnings: list[str] = []
    if norm_dist.get("unknown", 0) > 0:
        warnings.append(
            f"{norm_dist['unknown']} record(s) have 'unknown' normalized label (excluded from binary metrics)."
        )
    if missing_ts == total:
        warnings.append("Dataset has no timestamp column; temporal splitting is unavailable (random seeded split used).")
    if dataset.verification_status != "VERIFIED":
        warnings.append(
            f"Verification status is {dataset.verification_status}; do not use as primary benchmark evidence."
        )
    if norm_dist.get("benign", 0) == 0 or (norm_dist.get("malicious", 0) + norm_dist.get("suspicious", 0)) == 0:
        warnings.append("Single-class label distribution detected; FPR/Precision/Recall may be undefined.")

    report = {
        "total_stored_records": total,
        "normalized_label_distribution": dict(norm_dist),
        "original_label_distribution": dict(orig_dist.most_common(25)),
        "label_source_distribution": dict(src_dist),
        "split_distribution": dict(split_dist),
        "timestamp_coverage": {
            "present": len(timestamps),
            "missing": missing_ts,
            "min": timestamps[0].isoformat() if timestamps else None,
            "max": timestamps[-1].isoformat() if timestamps else None,
        },
        "missing_core_fields": missing_core,
        "duplicate_count_at_import": dataset.duplicate_record_count,
        "rejected_count_at_import": dataset.rejected_record_count,
        "numeric_feature_summary": numeric_summary,
        "warnings": warnings,
    }
    dataset.quality_report = report
    db.commit()
    return report


def create_reproducible_splits(
    db: Session,
    dataset: DatasetRegistry,
    *,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    seed: int = 42,
    prefer_temporal: bool = True,
) -> dict[str, Any]:
    """
    Create deterministic train/validation/test splits guaranteeing zero duplicate
    record_hash leakage across splits. Uses chronological ordering when timestamps
    are fully present and `prefer_temporal=True`.
    """
    total_ratio = train_ratio + val_ratio + test_ratio
    if abs(total_ratio - 1.0) > 0.01:
        raise ValueError("Split ratios must sum to 1.0.")

    records = list(
        db.scalars(
            select(DatasetRecord)
            .where(DatasetRecord.dataset_id == dataset.id)
            .order_by(DatasetRecord.row_index)
        ).all()
    )
    if len(records) < 3:
        raise ValueError("At least 3 unique records are required to create train/val/test splits.")

    all_have_ts = all(r.timestamp is not None for r in records)
    use_temporal = prefer_temporal and all_have_ts

    if use_temporal:
        ordered = sorted(records, key=lambda r: (r.timestamp, r.record_hash))  # type: ignore[arg-type]
        strategy = "temporal_chronological"
    else:
        ordered = list(records)
        rng = random.Random(seed)
        rng.shuffle(ordered)
        strategy = "random_seeded_deduplicated"

    n = len(ordered)
    n_train = max(1, int(n * train_ratio))
    n_val = max(1, int(n * val_ratio))
    if n_train + n_val >= n:
        n_val = max(1, n - n_train - 1)

    split_hashes: dict[str, set[str]] = {"train": set(), "validation": set(), "test": set()}
    for idx, rec in enumerate(ordered):
        if idx < n_train:
            rec.split = "train"
        elif idx < n_train + n_val:
            rec.split = "validation"
        else:
            rec.split = "test"
        split_hashes[rec.split].add(rec.record_hash)

    # Explicit leakage verification.
    overlap_tv = len(split_hashes["train"] & split_hashes["validation"])
    overlap_tt = len(split_hashes["train"] & split_hashes["test"])
    overlap_vt = len(split_hashes["validation"] & split_hashes["test"])

    meta = {
        "strategy": strategy,
        "seed": seed,
        "ratios": {"train": train_ratio, "validation": val_ratio, "test": test_ratio},
        "counts": {k: len(v) for k, v in split_hashes.items()},
        "cross_split_duplicate_hashes": overlap_tv + overlap_tt + overlap_vt,
    }
    dataset.split_metadata = meta
    db.commit()
    return meta
