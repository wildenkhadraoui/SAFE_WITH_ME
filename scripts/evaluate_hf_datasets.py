"""Import and evaluate real downloaded Hugging Face datasets into an isolated SQLite DB.

Produces genuine measured results at docs/phase6_hf_eval_results.json without
modifying production detection rule thresholds or touching live PostgreSQL data.
"""

from __future__ import annotations

import hashlib
import json
import sys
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
from app.datasets.evaluator import (  # noqa: E402
    build_ai_evaluation_examples,
    evaluate_detection_rules_on_dataset,
)
from app.datasets.importer import import_dataset_bytes  # noqa: E402
from app.datasets.quality import (  # noqa: E402
    compute_quality_report,
    create_reproducible_splits,
)
from app.models.datasets import DatasetRegistry  # noqa: E402


def main() -> None:
    manifest_path = ROOT / "data" / "datasets" / "download_manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing manifest: {manifest_path}")

    manifest: list[dict[str, Any]] = json.loads(manifest_path.read_text(encoding="utf-8"))
    catalog_by_repo = {c["huggingface_repo_id"]: c for c in CURATED_DATASET_CATALOG}

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)

    results: list[dict[str, Any]] = []
    with Session(engine) as db:
        for entry in manifest:
            repo_id = entry["repo_id"]
            local_path = ROOT / entry["local_path"].replace("\\", "/")
            raw_bytes = local_path.read_bytes()
            actual_sha256 = hashlib.sha256(raw_bytes).hexdigest()
            sha_match = actual_sha256 == entry["sha256"]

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

            import_report = import_dataset_bytes(
                db,
                dataset=ds,
                filename=local_path.name,
                data=raw_bytes,
                max_upload_mb=50,
                max_records=5000,
                actor="phase6_eval_script",
            )
            quality_report = compute_quality_report(db, ds)
            split_meta = create_reproducible_splits(
                db,
                ds,
                train_ratio=0.70,
                val_ratio=0.15,
                test_ratio=0.15,
                seed=42,
                prefer_temporal=True,
            )
            compute_quality_report(db, ds)
            evaluation = evaluate_detection_rules_on_dataset(
                db, ds, split="test", actor="phase6_eval_script"
            )
            ai_examples = build_ai_evaluation_examples(db, ds, split="test", limit=3)

            results.append(
                {
                    "name": ds.name,
                    "repo_id": repo_id,
                    "revision": entry["revision"],
                    "local_file": str(local_path.relative_to(ROOT)).replace("\\", "/"),
                    "size_bytes": len(raw_bytes),
                    "expected_sha256": entry["sha256"],
                    "actual_sha256": actual_sha256,
                    "sha256_verified": sha_match,
                    "verification_status": ds.verification_status,
                    "source_kind": ds.source_kind,
                    "license_name": ds.license_name,
                    "import_status": ds.import_status,
                    "validation_status": ds.validation_status,
                    "import_report": import_report,
                    "quality_report": quality_report,
                    "split_metadata": split_meta,
                    "evaluation": {
                        "split_evaluated": evaluation.split_evaluated,
                        "is_primary_eligible": evaluation.is_primary_eligible,
                        "records_evaluated": evaluation.records_evaluated,
                        "excluded_unknown_labels": evaluation.excluded_unknown_labels,
                        "precision": evaluation.precision,
                        "recall": evaluation.recall,
                        "f1_score": evaluation.f1_score,
                        "accuracy": evaluation.accuracy,
                        "false_positive_rate": evaluation.false_positive_rate,
                        "confusion_matrix": evaluation.confusion_matrix,
                        "per_rule_results": evaluation.per_rule_results,
                        "limitations": evaluation.limitations,
                    },
                    "sample_ai_example_count": len(ai_examples),
                    "sample_feature_count": len(ds.feature_schema),
                    "sample_features": ds.feature_schema[:15],
                }
            )
            print(
                f"[{ds.verification_status}] {repo_id}: sha_ok={sha_match}, "
                f"seen={import_report['total_records_seen']}, "
                f"imported={import_report['imported_records']}, "
                f"dup={import_report['duplicate_records']}, "
                f"rej={import_report['rejected_records']}, "
                f"split={split_meta['strategy']} overlap={split_meta['cross_split_duplicate_hashes']}, "
                f"eval_n={evaluation.records_evaluated} "
                f"cm={evaluation.confusion_matrix} "
                f"eligible={evaluation.is_primary_eligible}"
            )

    out_path = ROOT / "docs" / "phase6_hf_eval_results.json"
    out_path.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
