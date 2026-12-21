"""Phase 12 advanced AI evaluation utilities: IR ranking metrics (nDCG@k, Recall@k, MRR),
citation normalization/grounding audit, and append-only experiment comparison store.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

_CITATION_ID_RE = re.compile(r"\bK(\d+)\b")
_FILENAME_RE = re.compile(r"([A-Za-z0-9_.\-]+\.(?:md|txt|pdf|json|csv))", re.IGNORECASE)


def _repo_root() -> Path:
    here = Path(__file__).resolve()
    for candidate in (here.parents[3], here.parents[2]):
        if (candidate / "docs").is_dir():
            return candidate
    return here.parents[3]


def phase12_results_dir() -> Path:
    return _repo_root() / "docs" / "phase12_experiments"


def compute_ndcg_at_k(ranked_items: list[str], relevant_items: set[str], k: int) -> float:
    """Binary-relevance nDCG@k in [0.0, 1.0]."""
    if k <= 0 or not relevant_items:
        return 0.0
    rel = {r.lower() for r in relevant_items}
    dcg = 0.0
    seen: set[str] = set()
    for idx, item in enumerate(ranked_items[:k], start=1):
        low = item.lower()
        if low in rel and low not in seen:
            dcg += 1.0 / math.log2(idx + 1)
            seen.add(low)
    ideal_hits = min(len(rel), k)
    idcg = sum(1.0 / math.log2(i + 1) for i in range(1, ideal_hits + 1))
    return round(dcg / idcg, 4) if idcg > 0 else 0.0


def compute_recall_at_k(ranked_items: list[str], relevant_items: set[str], k: int) -> float:
    if k <= 0 or not relevant_items:
        return 0.0
    rel = {r.lower() for r in relevant_items}
    hits = {x.lower() for x in ranked_items[:k]} & rel
    return round(len(hits) / len(rel), 4)


def compute_mrr(ranked_items: list[str], relevant_items: set[str]) -> float:
    rel = {r.lower() for r in relevant_items}
    for idx, item in enumerate(ranked_items, start=1):
        if item.lower() in rel:
            return round(1.0 / idx, 4)
    return 0.0


def validate_rag_citations(
    *,
    cited_text: str,
    explicit_citations: list[str],
    retrieved_chunks: list[dict[str, Any]],
) -> dict[str, Any]:
    """Validate both [filename.ext] and K1..Kn references against retrieved chunks."""
    allowed_files = {
        str(c.get("filename", "")).lower(): str(c.get("filename", ""))
        for c in retrieved_chunks
        if c.get("filename")
    }
    id_to_file = {
        idx: str(c.get("filename", ""))
        for idx, c in enumerate(retrieved_chunks, start=1)
        if c.get("filename")
    }

    found_files: list[str] = []
    for raw in [*explicit_citations, *_FILENAME_RE.findall(cited_text or "")]:
        cleaned = raw.strip("[]() ").lower()
        if cleaned:
            found_files.append(cleaned)
    for k_idx in _CITATION_ID_RE.findall(cited_text or ""):
        mapped = id_to_file.get(int(k_idx))
        if mapped:
            found_files.append(mapped.lower())

    unique_cited = list(dict.fromkeys(found_files))
    if not unique_cited:
        return {
            "citation_count": 0,
            "valid_citations": [],
            "fabricated_citations": [],
            "correctness": 1.0 if not allowed_files else 0.0,
        }
    valid = [f for f in unique_cited if f in allowed_files]
    fabricated = [f for f in unique_cited if f not in allowed_files]
    return {
        "citation_count": len(unique_cited),
        "valid_citations": valid,
        "fabricated_citations": fabricated,
        "correctness": round(len(valid) / len(unique_cited), 4),
    }


def list_all_experiments() -> list[dict[str, Any]]:
    """Return historical Phase 7 benchmark plus all saved Phase 12 experiment JSON files."""
    experiments: list[dict[str, Any]] = []
    p7_path = _repo_root() / "docs" / "phase7_benchmark_results.json"
    if p7_path.exists():
        try:
            p7 = json.loads(p7_path.read_text(encoding="utf-8"))
            for cfg_name, payload in (p7.get("ablations") or {}).items():
                experiments.append(
                    {
                        "experiment_id": f"phase7_{cfg_name}",
                        "phase": "Phase 7",
                        "model": p7.get("model", "qwen2.5:1.5b"),
                        "config": cfg_name,
                        "timestamp_utc": p7.get("timestamp_utc"),
                        "metrics": payload.get("metrics", {}),
                        "status": "completed",
                    }
                )
        except (json.JSONDecodeError, OSError):
            pass

    exp_dir = phase12_results_dir()
    if exp_dir.is_dir():
        for fp in sorted(exp_dir.glob("*.json")):
            if fp.name.startswith(("rag_optimization", "security_v3")):
                continue
            try:
                data = json.loads(fp.read_text(encoding="utf-8"))
                for cfg_name, payload in (data.get("configs") or {}).items():
                    experiments.append(
                        {
                            "experiment_id": f"{fp.stem}_{cfg_name}",
                            "phase": "Phase 12",
                            "model": data.get("model"),
                            "config": cfg_name,
                            "timestamp_utc": data.get("timestamp_utc"),
                            "metrics": payload.get("metrics", {}),
                            "cold_latency_ms": payload.get("cold_latency_ms"),
                            "warm_latency_ms": payload.get("warm_latency_ms"),
                            "mean_tokens_per_sec": payload.get("mean_tokens_per_sec"),
                            "peak_rss_mb": data.get("peak_rss_mb"),
                            "status": data.get("status", "completed"),
                        }
                    )
            except (json.JSONDecodeError, OSError):
                continue
    return experiments


def load_phase12_artifact(filename: str) -> dict[str, Any] | None:
    target = phase12_results_dir() / filename
    if not target.is_file():
        return None
    try:
        return json.loads(target.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
