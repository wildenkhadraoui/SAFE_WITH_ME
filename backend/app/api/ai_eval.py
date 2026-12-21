"""Phase 7 & Phase 12 REST API endpoints for AI evaluation, benchmarking, RAG optimization, and security tests."""

from __future__ import annotations

import csv
import io
import json
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from app.ai_eval.dataset import load_eval_dataset, validate_eval_dataset
from app.ai_eval.phase12 import list_all_experiments, load_phase12_artifact
from app.ai_eval.service import (
    get_dataset_summary,
    get_evaluation_summary,
    get_model_comparison,
    load_saved_benchmark,
)
from app.api.ai import get_ai_service
from app.datasets.taxonomy import sanitize_csv_cell
from app.security.deps import require_permission
from app.services.ai.ai_service import AIService

router = APIRouter(
    prefix="/ai/evaluation",
    tags=["AI Model Evaluation"],
    dependencies=[Depends(require_permission("ai:read"))],
)


@router.get("/summary", summary="Latest Phase 7 benchmark results, model matrix, and feasibility")
def ai_eval_summary(service: AIService = Depends(get_ai_service)) -> dict[str, Any]:
    health = service.get_health()
    installed = [m.name for m in health.models] if health.reachable else None
    return get_evaluation_summary(installed_models=installed)


@router.get("/dataset", summary="Versioned AI evaluation dataset metadata, splits, and provenance")
def ai_eval_dataset() -> dict[str, Any]:
    return get_dataset_summary()


@router.post("/validate-dataset", summary="Validate AI evaluation dataset integrity and split isolation")
def ai_eval_validate_dataset() -> dict[str, Any]:
    examples = load_eval_dataset()
    return validate_eval_dataset(examples)


@router.get("/models", summary="Hardware-checked Ollama model candidates and live installed status")
def ai_eval_models(service: AIService = Depends(get_ai_service)) -> list[dict[str, Any]]:
    health = service.get_health()
    installed = [m.name for m in health.models] if health.reachable else None
    return get_model_comparison(installed_names=installed)


@router.get("/security", summary="Saved adversarial prompt-injection and AI safety evaluation results")
def ai_eval_security() -> dict[str, Any]:
    saved = load_saved_benchmark()
    if not saved:
        return {"status": "pending", "results": None}
    return {
        "status": "completed",
        "model": saved.get("model"),
        "timestamp_utc": saved.get("timestamp_utc"),
        "security_summary": saved.get("security_evaluation", {}),
    }


@router.get("/experiments", summary="Append-only comparison of all saved Phase 7 and Phase 12 experiments")
def ai_eval_experiments() -> list[dict[str, Any]]:
    return list_all_experiments()


@router.get("/rag-optimization", summary="Saved Phase 12 RAG optimization sweep (nDCG@k, Recall@k, MRR, reranking)")
def ai_eval_rag_optimization() -> dict[str, Any]:
    data = load_phase12_artifact("rag_optimization.json")
    if not data:
        return {"status": "pending", "results": None}
    return {"status": "completed", **data}


@router.get("/security-v3", summary="Saved Phase 12 30-case adversarial prompt-injection evaluation")
def ai_eval_security_v3() -> dict[str, Any]:
    data = load_phase12_artifact("security_v3.json")
    if not data:
        return {"status": "pending", "results": None}
    return {"status": "completed", **data}


@router.get("/export", summary="Export sanitized JSON or CSV comparison across all saved AI experiments")
def ai_eval_export(
    export_format: Literal["json", "csv"] = Query(default="json", alias="format"),
) -> StreamingResponse:
    rows = list_all_experiments()
    if export_format == "json":
        buf = io.BytesIO(json.dumps(rows, indent=2).encode("utf-8"))
        return StreamingResponse(
            buf,
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="safe_with_me_ai_experiments.json"'},
        )
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(
        [
            "experiment_id",
            "phase",
            "model",
            "config",
            "json_validity_rate",
            "mean_evidence_grounding",
            "mean_citation_correctness",
            "mean_mitre_accuracy",
            "hallucination_rate",
            "uncertainty_calibration_rate",
            "mean_latency_ms",
            "mean_tokens_per_sec",
        ]
    )
    for r in rows:
        m = r.get("metrics") or {}
        w.writerow(
            [
                sanitize_csv_cell(r.get("experiment_id")),
                sanitize_csv_cell(r.get("phase")),
                sanitize_csv_cell(r.get("model")),
                sanitize_csv_cell(r.get("config")),
                sanitize_csv_cell(m.get("json_validity_rate")),
                sanitize_csv_cell(m.get("mean_evidence_grounding")),
                sanitize_csv_cell(m.get("mean_citation_correctness")),
                sanitize_csv_cell(m.get("mean_mitre_accuracy")),
                sanitize_csv_cell(m.get("hallucination_rate")),
                sanitize_csv_cell(m.get("uncertainty_calibration_rate")),
                sanitize_csv_cell(m.get("mean_latency_ms")),
                sanitize_csv_cell(r.get("mean_tokens_per_sec")),
            ]
        )
    buf = io.BytesIO(out.getvalue().encode("utf-8"))
    return StreamingResponse(
        buf,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="safe_with_me_ai_experiments.csv"'},
    )
