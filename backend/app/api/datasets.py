"""Phase 6 REST API endpoints for Cybersecurity Dataset Engineering & Detection Evaluation."""

from __future__ import annotations

import csv
import io
import json
import math
from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.api.ai import verify_optional_ai_key
from app.core.config import get_settings
from app.database.session import get_db
from app.datasets.catalog import CURATED_DATASET_CATALOG
from app.datasets.evaluator import build_ai_evaluation_examples, evaluate_detection_rules_on_dataset
from app.datasets.importer import import_dataset_bytes, validate_dataset_file
from app.datasets.quality import compute_quality_report, create_reproducible_splits
from app.datasets.taxonomy import sanitize_csv_cell
from app.models.datasets import DatasetEvaluation, DatasetRecord, DatasetRegistry
from app.models.foundation import AuditLog
from app.schemas.datasets import (
    CatalogDatasetItem,
    DatasetAIExamplesResponse,
    DatasetCreateRequest,
    DatasetDetail,
    DatasetEvaluateRequest,
    DatasetEvaluationResponse,
    DatasetImportResponse,
    DatasetSplitRequest,
    DatasetSummary,
    PaginatedDatasetsResponse,
)
from app.security.deps import require_permission

router = APIRouter(
    prefix="/datasets",
    tags=["Dataset Intelligence"],
    dependencies=[Depends(require_permission("datasets:read"))],
)

ALLOWED_SOURCE_KINDS = {"public_benchmark", "synthetic", "operational"}
ALLOWED_VERIFICATION = {"VERIFIED", "PARTIALLY_VERIFIED", "UNVERIFIED"}


def _get_dataset_or_404(db: Session, dataset_id: str) -> DatasetRegistry:
    ds = db.scalar(select(DatasetRegistry).where(DatasetRegistry.id == dataset_id))
    if ds is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")
    return ds


@router.get(
    "/catalog",
    response_model=list[CatalogDatasetItem],
    summary="Curated, provenance-checked Hugging Face cybersecurity dataset catalog",
)
def get_dataset_catalog() -> list[CatalogDatasetItem]:
    return [CatalogDatasetItem(**item) for item in CURATED_DATASET_CATALOG]


@router.get(
    "",
    response_model=PaginatedDatasetsResponse,
    summary="List registered cybersecurity datasets with filtering and pagination",
)
def list_datasets(
    db: Session = Depends(get_db),
    q: str | None = Query(default=None, max_length=200),
    source_kind: str | None = Query(default=None, max_length=40),
    verification_status: str | None = Query(default=None, max_length=32),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PaginatedDatasetsResponse:
    stmt = select(DatasetRegistry)
    if q and q.strip():
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                DatasetRegistry.name.ilike(pat),
                DatasetRegistry.huggingface_repo_id.ilike(pat),
                DatasetRegistry.original_publisher.ilike(pat),
                DatasetRegistry.license_name.ilike(pat),
            )
        )
    if source_kind:
        stmt = stmt.where(DatasetRegistry.source_kind == source_kind.strip().lower())
    if verification_status:
        stmt = stmt.where(DatasetRegistry.verification_status == verification_status.strip().upper())

    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    rows = db.scalars(
        stmt.order_by(desc(DatasetRegistry.updated_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 0
    return PaginatedDatasetsResponse(
        items=[DatasetSummary.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post(
    "",
    response_model=DatasetDetail,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_optional_ai_key), Depends(require_permission("datasets:manage"))],
    summary="Register cybersecurity dataset metadata and provenance",
)
def register_dataset(
    payload: DatasetCreateRequest,
    db: Session = Depends(get_db),
) -> DatasetDetail:
    ds = DatasetRegistry(
        name=payload.name.strip(),
        version=payload.version.strip(),
        source_kind=payload.source_kind,
        huggingface_repo_id=payload.huggingface_repo_id.strip() if payload.huggingface_repo_id else None,
        huggingface_revision=payload.huggingface_revision.strip() if payload.huggingface_revision else None,
        original_publisher=payload.original_publisher.strip(),
        original_url=payload.original_url.strip() if payload.original_url else None,
        license_name=payload.license_name.strip(),
        verification_status=payload.verification_status,
        file_format=payload.file_format.strip().lower(),
        notes=payload.notes.strip(),
    )
    db.add(ds)
    db.flush()
    db.add(
        AuditLog(
            actor="api_user",
            action="dataset.register",
            resource_type="dataset_registry",
            resource_id=ds.id,
            outcome="success",
            details=f"name={ds.name} status={ds.verification_status} kind={ds.source_kind}",
        )
    )
    db.commit()
    db.refresh(ds)
    return DatasetDetail.model_validate(ds)


@router.post(
    "/import",
    response_model=DatasetImportResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_optional_ai_key), Depends(require_permission("datasets:manage"))],
    summary="Safely upload, validate, normalize, deduplicate, and register a dataset file",
)
async def import_dataset(
    file: UploadFile = File(...),
    name: str | None = Form(default=None),
    version: str = Form(default="1.0.0"),
    source_kind: str = Form(default="public_benchmark"),
    huggingface_repo_id: str | None = Form(default=None),
    huggingface_revision: str | None = Form(default=None),
    original_publisher: str = Form(default="Unknown"),
    original_url: str | None = Form(default=None),
    license_name: str = Form(default="Unspecified"),
    verification_status: str = Form(default="UNVERIFIED"),
    notes: str = Form(default=""),
    dataset_id: str | None = Form(default=None),
    max_records: int = Form(default=5000, ge=1, le=25000),
    sampling_strategy: str = Form(default="stratified"),
    sampling_seed: int = Form(default=42, ge=0, le=1_000_000),
    label_map_json: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> DatasetImportResponse:
    settings = get_settings()
    norm_kind = source_kind.strip().lower()
    if norm_kind not in ALLOWED_SOURCE_KINDS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Invalid source_kind '{source_kind}'. Allowed: {sorted(ALLOWED_SOURCE_KINDS)}.",
        )
    norm_ver = verification_status.strip().upper()
    if norm_ver not in ALLOWED_VERIFICATION:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Invalid verification_status '{verification_status}'. Allowed: {sorted(ALLOWED_VERIFICATION)}.",
        )

    custom_label_map: dict[str, str] | None = None
    if label_map_json and label_map_json.strip():
        try:
            parsed_map = json.loads(label_map_json)
            if not isinstance(parsed_map, dict):
                raise ValueError("label_map_json must be a JSON object.")
            custom_label_map = {str(k): str(v) for k, v in parsed_map.items()}
        except (json.JSONDecodeError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Invalid label_map_json: {exc}",
            ) from exc

    max_bytes = settings.dataset_max_upload_mb * 1024 * 1024
    # Bounded read prevents memory exhaustion on oversized uploads.
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Dataset file exceeds maximum allowed size ({settings.dataset_max_upload_mb} MB).",
        )

    filename = file.filename or "dataset.csv"
    try:
        safe_name, file_format = validate_dataset_file(filename, len(data), settings.dataset_max_upload_mb)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

    if dataset_id:
        ds = _get_dataset_or_404(db, dataset_id)
    else:
        ds = DatasetRegistry(
            name=(name.strip() if name and name.strip() else safe_name),
            version=version.strip()[:64],
            source_kind=norm_kind,
            huggingface_repo_id=huggingface_repo_id.strip()[:200] if huggingface_repo_id else None,
            huggingface_revision=huggingface_revision.strip()[:64] if huggingface_revision else None,
            original_publisher=original_publisher.strip()[:200],
            original_url=original_url.strip()[:512] if original_url else None,
            license_name=license_name.strip()[:160],
            verification_status=norm_ver,
            file_format=file_format,
            notes=notes.strip()[:2000],
        )
        db.add(ds)
        db.commit()
        db.refresh(ds)

    try:
        import_report = import_dataset_bytes(
            db,
            dataset=ds,
            filename=safe_name,
            data=data,
            max_upload_mb=settings.dataset_max_upload_mb,
            max_records=max_records,
            sampling_strategy=sampling_strategy,
            sampling_seed=sampling_seed,
            label_map=custom_label_map,
            actor="api_user",
        )
        compute_quality_report(db, ds)
    except (ValueError, json.JSONDecodeError) as exc:
        ds.import_status = "failed"
        ds.validation_status = "invalid"
        db.commit()
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

    db.refresh(ds)
    return DatasetImportResponse(
        dataset=DatasetDetail.model_validate(ds),
        import_report=import_report,
    )


@router.get(
    "/{dataset_id}",
    response_model=DatasetDetail,
    summary="Get dataset metadata, provenance, import report, and quality summary",
)
def get_dataset(dataset_id: str, db: Session = Depends(get_db)) -> DatasetDetail:
    ds = _get_dataset_or_404(db, dataset_id)
    return DatasetDetail.model_validate(ds)


@router.delete(
    "/{dataset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_optional_ai_key), Depends(require_permission("datasets:manage"))],
    summary="Delete a registered dataset, its records, and saved evaluations",
)
def delete_dataset(dataset_id: str, db: Session = Depends(get_db)) -> None:
    ds = _get_dataset_or_404(db, dataset_id)
    ds_name = ds.name
    db.delete(ds)
    db.add(
        AuditLog(
            actor="api_user",
            action="dataset.delete",
            resource_type="dataset_registry",
            resource_id=dataset_id,
            outcome="success",
            details=f"name={ds_name}",
        )
    )
    db.commit()


@router.get(
    "/{dataset_id}/quality",
    summary="Compute and return dataset quality, completeness, and label distribution report",
)
def get_dataset_quality(dataset_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    ds = _get_dataset_or_404(db, dataset_id)
    return compute_quality_report(db, ds)


@router.get(
    "/{dataset_id}/statistics",
    summary="Return concise dataset statistics, label counts, and split distribution",
)
def get_dataset_statistics(dataset_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    ds = _get_dataset_or_404(db, dataset_id)
    report = ds.quality_report or compute_quality_report(db, ds)
    return {
        "dataset_id": ds.id,
        "name": ds.name,
        "source_kind": ds.source_kind,
        "verification_status": ds.verification_status,
        "total_records_seen": ds.record_count,
        "stored_records": report.get("total_stored_records", 0),
        "duplicate_records": ds.duplicate_record_count,
        "rejected_records": ds.rejected_record_count,
        "normalized_label_distribution": report.get("normalized_label_distribution", {}),
        "original_label_distribution": report.get("original_label_distribution", {}),
        "split_distribution": report.get("split_distribution", {}),
        "timestamp_coverage": report.get("timestamp_coverage", {}),
        "split_metadata": ds.split_metadata or {},
    }


@router.post(
    "/{dataset_id}/split",
    dependencies=[Depends(verify_optional_ai_key), Depends(require_permission("datasets:manage"))],
    summary="Create reproducible, leakage-free train/validation/test splits",
)
def split_dataset(
    dataset_id: str,
    payload: DatasetSplitRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ds = _get_dataset_or_404(db, dataset_id)
    try:
        meta = create_reproducible_splits(
            db,
            ds,
            train_ratio=payload.train_ratio,
            val_ratio=payload.val_ratio,
            test_ratio=payload.test_ratio,
            seed=payload.seed,
            prefer_temporal=payload.prefer_temporal,
        )
        compute_quality_report(db, ds)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    db.add(
        AuditLog(
            actor="api_user",
            action="dataset.split",
            resource_type="dataset_registry",
            resource_id=ds.id,
            outcome="success",
            details=(
                f"strategy={meta['strategy']} seed={meta['seed']} "
                f"overlap={meta['cross_split_duplicate_hashes']}"
            ),
        )
    )
    db.commit()
    return meta


@router.post(
    "/{dataset_id}/evaluate",
    response_model=DatasetEvaluationResponse,
    dependencies=[Depends(verify_optional_ai_key), Depends(require_permission("datasets:manage"))],
    summary="Evaluate existing SAFE_WITH_ME detection rules against labeled dataset records",
)
def evaluate_dataset(
    dataset_id: str,
    payload: DatasetEvaluateRequest,
    db: Session = Depends(get_db),
) -> DatasetEvaluationResponse:
    ds = _get_dataset_or_404(db, dataset_id)
    ev = evaluate_detection_rules_on_dataset(db, ds, split=payload.split, actor="api_user")
    return DatasetEvaluationResponse.model_validate(ev)


@router.get(
    "/{dataset_id}/evaluation",
    response_model=list[DatasetEvaluationResponse],
    summary="Retrieve detection-rule evaluation history for a dataset",
)
def get_dataset_evaluations(
    dataset_id: str,
    db: Session = Depends(get_db),
) -> list[DatasetEvaluationResponse]:
    _get_dataset_or_404(db, dataset_id)
    rows = db.scalars(
        select(DatasetEvaluation)
        .where(DatasetEvaluation.dataset_id == dataset_id)
        .order_by(desc(DatasetEvaluation.created_at))
    ).all()
    return [DatasetEvaluationResponse.model_validate(r) for r in rows]


@router.get(
    "/{dataset_id}/ai-examples",
    response_model=DatasetAIExamplesResponse,
    summary="Structured passive-data evaluation examples prepared for future Phases 7–8",
)
def get_ai_evaluation_examples(
    dataset_id: str,
    split: Literal["train", "validation", "test", "all"] = Query(default="test"),
    limit: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
) -> DatasetAIExamplesResponse:
    ds = _get_dataset_or_404(db, dataset_id)
    examples = build_ai_evaluation_examples(db, ds, split=split, limit=limit)
    return DatasetAIExamplesResponse(
        dataset_id=ds.id,
        dataset_name=ds.name,
        verification_status=ds.verification_status,
        split=split,
        total=len(examples),
        note=(
            "Phase 6 interface only — no model fine-tuning is performed. "
            "Dataset labels are serialized strictly as passive untrusted data fields."
        ),
        examples=examples,
    )


@router.get(
    "/{dataset_id}/export",
    summary="Export dataset metadata, quality, evaluations, or sample records safely (CSV/JSON)",
)
def export_dataset(
    dataset_id: str,
    export_format: Literal["json", "csv"] = Query(default="json", alias="format"),
    include_records: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    ds = _get_dataset_or_404(db, dataset_id)
    evals = db.scalars(
        select(DatasetEvaluation)
        .where(DatasetEvaluation.dataset_id == ds.id)
        .order_by(desc(DatasetEvaluation.created_at))
    ).all()
    latest_eval = evals[0] if evals else None

    safe_slug = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in ds.name)[:60] or "dataset"

    if export_format == "json":
        payload: dict[str, Any] = {
            "dataset": DatasetDetail.model_validate(ds).model_dump(mode="json"),
            "latest_evaluation": (
                DatasetEvaluationResponse.model_validate(latest_eval).model_dump(mode="json")
                if latest_eval
                else None
            ),
            "evaluation_history_count": len(evals),
        }
        if include_records:
            recs = db.scalars(
                select(DatasetRecord)
                .where(DatasetRecord.dataset_id == ds.id)
                .order_by(DatasetRecord.row_index)
                .limit(200)
            ).all()
            payload["sample_records"] = [
                {
                    "row_index": r.row_index,
                    "split": r.split,
                    "original_label": r.original_label,
                    "normalized_label": r.normalized_label,
                    "label_source": r.label_source,
                    "normalized_event": r.normalized_event,
                }
                for r in recs
            ]
        buf = io.BytesIO(json.dumps(payload, indent=2, default=str).encode("utf-8"))
        return StreamingResponse(
            buf,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{safe_slug}_report.json"'},
        )

    # Formula-injection-safe CSV export (CWE-1236 mitigated via sanitize_csv_cell).
    out = io.StringIO()
    writer = csv.writer(out)
    if include_records:
        writer.writerow(
            [
                "row_index",
                "split",
                "original_label",
                "normalized_label",
                "label_source",
                "source_system",
                "event_category",
                "description",
                "source_ip",
                "destination_ip",
            ]
        )
        recs = db.scalars(
            select(DatasetRecord)
            .where(DatasetRecord.dataset_id == ds.id)
            .order_by(DatasetRecord.row_index)
            .limit(1000)
        ).all()
        for r in recs:
            ev = r.normalized_event or {}
            writer.writerow(
                [
                    sanitize_csv_cell(r.row_index),
                    sanitize_csv_cell(r.split),
                    sanitize_csv_cell(r.original_label),
                    sanitize_csv_cell(r.normalized_label),
                    sanitize_csv_cell(r.label_source),
                    sanitize_csv_cell(ev.get("source_system")),
                    sanitize_csv_cell(ev.get("event_category")),
                    sanitize_csv_cell(ev.get("description")),
                    sanitize_csv_cell(ev.get("source_ip")),
                    sanitize_csv_cell(ev.get("destination_ip")),
                ]
            )
    else:
        writer.writerow(["metric", "value"])
        rows_kv = [
            ("dataset_name", ds.name),
            ("version", ds.version),
            ("source_kind", ds.source_kind),
            ("huggingface_repo_id", ds.huggingface_repo_id),
            ("huggingface_revision", ds.huggingface_revision),
            ("license_name", ds.license_name),
            ("verification_status", ds.verification_status),
            ("file_sha256", ds.file_sha256),
            ("record_count_seen", ds.record_count),
            ("stored_valid_records", ds.valid_record_count),
            ("duplicate_records", ds.duplicate_record_count),
            ("rejected_records", ds.rejected_record_count),
        ]
        if latest_eval:
            cm = latest_eval.confusion_matrix or {}
            rows_kv.extend(
                [
                    ("eval_split", latest_eval.split_evaluated),
                    ("eval_is_primary_eligible", latest_eval.is_primary_eligible),
                    ("eval_records_evaluated", latest_eval.records_evaluated),
                    ("eval_excluded_unknown", latest_eval.excluded_unknown_labels),
                    ("eval_precision", latest_eval.precision),
                    ("eval_recall", latest_eval.recall),
                    ("eval_f1_score", latest_eval.f1_score),
                    ("eval_accuracy", latest_eval.accuracy),
                    ("eval_false_positive_rate", latest_eval.false_positive_rate),
                    ("eval_tp", cm.get("tp", 0)),
                    ("eval_fp", cm.get("fp", 0)),
                    ("eval_tn", cm.get("tn", 0)),
                    ("eval_fn", cm.get("fn", 0)),
                ]
            )
        for k, v in rows_kv:
            writer.writerow([sanitize_csv_cell(k), sanitize_csv_cell(v)])

    buf = io.BytesIO(out.getvalue().encode("utf-8"))
    return StreamingResponse(
        buf,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe_slug}_report.csv"'},
    )
