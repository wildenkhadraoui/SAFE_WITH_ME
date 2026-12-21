"""Service exposing saved Phase 7 AI benchmark results, dataset stats, and feasibility summary."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.ai_eval.dataset import load_eval_dataset, validate_eval_dataset
from app.ai_eval.model_candidates import OLLAMA_MODEL_CANDIDATES


def _repo_root() -> Path:
    here = Path(__file__).resolve()
    for candidate in (here.parents[3], here.parents[2]):
        if (candidate / "docs").is_dir():
            return candidate
    return here.parents[3]


def benchmark_results_path() -> Path:
    return _repo_root() / "docs" / "phase7_benchmark_results.json"


def load_saved_benchmark() -> dict[str, Any] | None:
    path = benchmark_results_path()
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def get_dataset_summary() -> dict[str, Any]:
    examples = load_eval_dataset()
    validation = validate_eval_dataset(examples)
    return {
        "version": "1.0.0",
        "path": "training/dataset/ai_eval_v1.jsonl",
        "validation": validation,
        "provenance_sources": sorted({e.source_name for e in examples}),
    }


def get_model_comparison(installed_names: list[str] | None = None) -> list[dict[str, Any]]:
    installed_set = {n.strip().lower() for n in (installed_names or [])}
    rows: list[dict[str, Any]] = []
    for item in OLLAMA_MODEL_CANDIDATES:
        row = dict(item)
        if installed_names is not None:
            row["installed_locally"] = item["model_tag"].lower() in installed_set
        rows.append(row)
    return rows


def get_evaluation_summary(installed_models: list[str] | None = None) -> dict[str, Any]:
    saved = load_saved_benchmark()
    return {
        "status": "completed" if saved else "pending",
        "dataset": get_dataset_summary(),
        "benchmark": saved,
        "model_candidates": get_model_comparison(installed_models),
        "fine_tuning_feasibility": {
            "status": "feasibility_studied_not_executed",
            "gpu": "NVIDIA GeForce RTX 3050 6GB Laptop GPU (6144 MiB VRAM)",
            "ram_gib": 31.71,
            "recommended_next_step": (
                "Keep Qwen2.5:1.5B + optimized hybrid RAG + prompt v2 as the current baseline; "
                "benchmark qwen2.5:3b Q4_K_M before attempting QLoRA. If fine-tuning is pursued in "
                "Phase 8+, use QLoRA (4-bit NF4, batch=1, grad_accum=16, r=8, WSL2/Linux or Colab T4) "
                "with a larger curated human-reviewed dataset (≥500–1,000 examples)."
            ),
        },
    }
