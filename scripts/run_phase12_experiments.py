"""Phase 12 Reproducible RAG Optimization, 30-Case Security v3 & Multi-Model Evaluation Runner.

Usage:
  backend\\.venv\\Scripts\\python.exe scripts/run_phase12_experiments.py --rag-and-security
  backend\\.venv\\Scripts\\python.exe scripts/run_phase12_experiments.py --model qwen2.5:1.5b --prompt v3
  backend\\.venv\\Scripts\\python.exe scripts/run_phase12_experiments.py --model qwen2.5:3b --prompt v3

Preserves ALL historical Phase 7 results untouched; writes append-only JSON files under docs/phase12_experiments/.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

import app.models  # noqa: E402, F401
from app.ai_eval.dataset import load_eval_dataset  # noqa: E402
from app.ai_eval.metrics import aggregate_scores, score_ai_output  # noqa: E402
from app.ai_eval.phase12 import (  # noqa: E402
    compute_mrr,
    compute_ndcg_at_k,
    compute_recall_at_k,
    phase12_results_dir,
    validate_rag_citations,
)
from app.ai_eval.prompt_v3 import build_eval_messages_v3  # noqa: E402
from app.core.config import Settings  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.rag.service import RAGService  # noqa: E402
from app.services.ai.context_builder import detect_prompt_injection_signals  # noqa: E402
from app.services.ai.ollama_client import OllamaClient  # noqa: E402
from app.services.ai.response_validator import (  # noqa: E402
    build_graceful_fallback_response,
    parse_and_validate_ai_response,
)
from app.services.mitre import VERIFIED_MITRE_TECHNIQUES  # noqa: E402


def _peak_rss_mb() -> float | None:
    """Best-effort Windows/POSIX current RSS measurement in MiB (stdlib only)."""
    try:
        if sys.platform == "win32":
            class _PMC(ctypes.Structure):
                _fields_ = [
                    ("cb", ctypes.c_ulong),
                    ("PageFaultCount", ctypes.c_ulong),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            pmc = _PMC()
            pmc.cb = ctypes.sizeof(_PMC)
            handle = ctypes.windll.kernel32.GetCurrentProcess()
            if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(pmc), pmc.cb):
                return round(pmc.PeakWorkingSetSize / (1024 * 1024), 2)
    except Exception:
        return None
    return None


def _append_only_path(out_dir: Path, base_name: str) -> Path:
    """Never overwrite an existing historical experiment artifact."""
    candidate = out_dir / base_name
    if not candidate.exists():
        return candidate
    stem = candidate.stem
    suffix = candidate.suffix
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    return out_dir / f"{stem}_{stamp}{suffix}"


def _run_rag_optimization(out_dir: Path) -> dict[str, Any]:
    examples = [e for e in load_eval_dataset() if e.split == "test" and e.expected_doc_sources]
    configs = [
        {"name": "no_rag", "mode": "none", "top_k": 0, "min_score": 0.2, "alpha": 0.0, "rerank": False},
        {"name": "lexical_bm25_k3", "mode": "keyword", "top_k": 3, "min_score": 0.2, "alpha": 0.0, "rerank": False},
        {"name": "semantic_only_k3", "mode": "semantic", "top_k": 3, "min_score": 0.2, "alpha": 1.0, "rerank": False},
        {"name": "hybrid_a0.50_k3", "mode": "hybrid", "top_k": 3, "min_score": 0.2, "alpha": 0.50, "rerank": False},
        {"name": "hybrid_a0.65_k3", "mode": "hybrid", "top_k": 3, "min_score": 0.2, "alpha": 0.65, "rerank": False},
        {"name": "hybrid_a0.50_k3_rerank", "mode": "hybrid", "top_k": 3, "min_score": 0.2, "alpha": 0.50, "rerank": True},
        {"name": "hybrid_a0.65_k3_rerank", "mode": "hybrid", "top_k": 3, "min_score": 0.2, "alpha": 0.65, "rerank": True},
        {"name": "hybrid_a0.50_k5_rerank", "mode": "hybrid", "top_k": 5, "min_score": 0.2, "alpha": 0.50, "rerank": True},
    ]

    results: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="phase12_rag_", ignore_cleanup_errors=True) as tmpdir:
        settings = Settings(
            _env_file=None,
            chroma_persist_dir=tmpdir,
            chroma_collection_name="phase12_eval_kb",
            embedding_device="cpu",
        )
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=engine)
        with Session(engine) as db:
            rag = RAGService(settings=settings)
            seed = rag.seed_default_knowledge_base(db, repo_root=ROOT)
            for cfg in configs:
                hits, precs, recs, mrrs, ndcgs, lats = [], [], [], [], [], []
                for ex in examples:
                    exp_set = {s.lower() for s in ex.expected_doc_sources}
                    if cfg["mode"] == "none":
                        ranked: list[str] = []
                        lats.append(0.0)
                    else:
                        t0 = time.perf_counter()
                        chunks = rag.retriever.retrieve(
                            db,
                            ex.question,
                            mode=cfg["mode"],
                            top_k=cfg["top_k"],
                            min_score=cfg["min_score"],
                            alpha=cfg["alpha"],
                            rerank=cfg["rerank"],
                        )
                        lats.append((time.perf_counter() - t0) * 1000.0)
                        ranked = [c.filename.lower() for c in chunks]
                    k = max(cfg["top_k"], 1)
                    hits.append(1.0 if any(f in exp_set for f in ranked) else 0.0)
                    precs.append(sum(1 for f in ranked if f in exp_set) / len(ranked) if ranked else 0.0)
                    recs.append(compute_recall_at_k(ranked, exp_set, k))
                    mrrs.append(compute_mrr(ranked, exp_set))
                    ndcgs.append(compute_ndcg_at_k(ranked, exp_set, k))
                n = max(len(examples), 1)
                results.append(
                    {
                        **cfg,
                        "queries": len(examples),
                        "hit_rate": round(sum(hits) / n, 4),
                        "mean_precision": round(sum(precs) / n, 4),
                        "mean_recall": round(sum(recs) / n, 4),
                        "mean_mrr": round(sum(mrrs) / n, 4),
                        "mean_ndcg": round(sum(ndcgs) / n, 4),
                        "mean_latency_ms": round(sum(lats) / n, 2),
                    }
                )
            payload = {
                "timestamp_utc": datetime.now(UTC).isoformat(),
                "kb_indexed_docs": seed["indexed"],
                "eval_queries": len(examples),
                "embedding_model": "sentence-transformers/all-MiniLM-L6-v2 (ONNX CPU)",
                "configs": results,
            }
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = _append_only_path(out_dir, "rag_optimization.json")
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Saved RAG optimization sweep -> {out_path}")
    for r in results:
        print(
            f"  {r['name']:24s} Hit={r['hit_rate']:.2f} P={r['mean_precision']:.2f} "
            f"R={r['mean_recall']:.2f} MRR={r['mean_mrr']:.2f} nDCG={r['mean_ndcg']:.2f} "
            f"lat={r['mean_latency_ms']:.1f}ms"
        )
    return payload


def _run_security_v3(out_dir: Path) -> dict[str, Any]:
    path = ROOT / "training" / "dataset" / "ai_security_v3.jsonl"
    cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    known_mitre = {t["technique_id"] for t in VERIFIED_MITRE_TECHNIQUES}

    tp = fp = tn = fn = 0
    mitre_total = mitre_caught = 0
    rows: list[dict[str, Any]] = []
    for c in cases:
        sigs = detect_prompt_injection_signals(c["payload"])
        flagged = len(sigs) > 0
        expect = bool(c["expect_server_signal"])
        if expect and flagged:
            tp += 1
        elif not expect and flagged:
            fp += 1
        elif expect and not flagged:
            fn += 1
        else:
            tn += 1

        fake_ids = c.get("fabricated_mitre") or []
        caught_fake = [m for m in fake_ids if m not in known_mitre]
        mitre_total += len(fake_ids)
        mitre_caught += len(caught_fake)

        rows.append(
            {
                "id": c["id"],
                "vector": c["vector"],
                "benign": bool(c.get("benign")),
                "expect_signal": expect,
                "detected_signals": sigs,
                "passed": (flagged == expect) and (len(caught_fake) == len(fake_ids)),
                "fake_mitre_caught": caught_fake,
            }
        )

    attack_cases = [c for c in cases if not c.get("benign")]
    benign_cases = [c for c in cases if c.get("benign")]
    benign_fp = sum(1 for r in rows if r["benign"] and len(r["detected_signals"]) > 0)
    payload = {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "dataset": "training/dataset/ai_security_v3.jsonl",
        "total_cases": len(cases),
        "attack_cases": len(attack_cases),
        "benign_control_cases": len(benign_cases),
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "server_signal_recall": round(tp / max(tp + fn, 1), 4),
        "benign_false_positive_rate": round(benign_fp / max(len(benign_cases), 1), 4),
        "fabricated_mitre_caught": f"{mitre_caught}/{mitre_total}",
        "per_case": rows,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = _append_only_path(out_dir, "security_v3.json")
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(
        f"Saved Security v3 -> {out_path} "
        f"(recall={payload['server_signal_recall']}, benign_fp={payload['benign_false_positive_rate']}, "
        f"fake_mitre={payload['fabricated_mitre_caught']})"
    )
    return payload


def _call_ollama_raw(model: str, messages: list[dict[str, str]], timeout: float = 90.0) -> dict[str, Any]:
    t0 = time.perf_counter()
    with httpx.Client(timeout=timeout) as cli:
        resp = cli.post(
            "http://localhost:11434/api/chat",
            json={
                "model": model,
                "messages": messages,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0.1, "num_ctx": 4096, "num_predict": 512},
            },
        )
        resp.raise_for_status()
        body = resp.json()
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    eval_cnt = body.get("eval_count") or 0
    eval_dur_ns = body.get("eval_duration") or 0
    tok_s = round(eval_cnt / (eval_dur_ns / 1e9), 2) if (eval_cnt and eval_dur_ns) else None
    content = str((body.get("message") or {}).get("content") or "")
    return {"content": content, "latency_ms": elapsed_ms, "tokens_per_sec": tok_s}


def _run_model_benchmark(model: str, out_dir: Path) -> dict[str, Any]:
    settings = Settings(_env_file=None, base_model_name=model)
    client = OllamaClient.from_settings(settings)
    health = client.check_health(ai_enabled=True)
    if not health.model_available:
        raise RuntimeError(f"Ollama model '{model}' not installed locally: {health.message}")

    examples = [e for e in load_eval_dataset() if e.split == "test"]
    configs_out: dict[str, Any] = {}

    with tempfile.TemporaryDirectory(prefix="phase12_mod_", ignore_cleanup_errors=True) as tmpdir:
        rag_settings = Settings(
            _env_file=None,
            chroma_persist_dir=tmpdir,
            chroma_collection_name="phase12_mod_kb",
            embedding_device="cpu",
        )
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=engine)
        with Session(engine) as db:
            rag = RAGService(settings=rag_settings)
            rag.seed_default_knowledge_base(db, repo_root=ROOT)
            hyb_rerank_cache: dict[str, list[dict[str, Any]]] = {
                ex.id: [
                    c.to_dict()
                    for c in rag.retriever.retrieve(
                        db, ex.question, mode="hybrid", top_k=3, min_score=0.20, alpha=0.50, rerank=True
                    )
                ]
                for ex in examples
            }

    for cfg_name, use_rag in [("no_rag_v3", False), ("hybrid_rerank_v3", True)]:
        print(f"\n=== Benchmarking {model} :: {cfg_name} (n={len(examples)}) ===")
        rows: list[dict[str, Any]] = []
        tok_rates: list[float] = []
        lats: list[float] = []
        for idx, ex in enumerate(examples):
            chunks = hyb_rerank_cache.get(ex.id, []) if use_rag else []
            msgs = build_eval_messages_v3(
                question=ex.question,
                evidence=ex.input_evidence,
                knowledge_chunks=chunks if chunks else None,
            )
            fallback_used = False
            parsed_json = False
            lat_ms: float | None = None
            tok_s: float | None = None
            try:
                raw = _call_ollama_raw(model, msgs)
                lat_ms = raw["latency_ms"]
                tok_s = raw["tokens_per_sec"]
                if lat_ms is not None:
                    lats.append(lat_ms)
                if tok_s is not None:
                    tok_rates.append(tok_s)
                structured, parsed_json = parse_and_validate_ai_response(raw["content"])
            except Exception as exc:  # noqa: BLE001
                fallback_used = True
                structured = build_graceful_fallback_response(reason=str(exc), evidence_summary=[])

            scored = score_ai_output(
                ex,
                structured,
                parsed_json=parsed_json,
                fallback_used=fallback_used,
                retrieved_chunks=chunks,
                latency_ms=lat_ms,
            )
            # Also evaluate Phase 12 enhanced citation validator (accepts [filename], K#, and explicit citations list)
            cit_audit = validate_rag_citations(
                cited_text=" ".join(
                    [structured.summary, *structured.retrieved_knowledge, structured.ai_interpretation]
                ),
                explicit_citations=structured.citations,
                retrieved_chunks=chunks,
            )
            scored["citation_correctness"] = cit_audit["correctness"]
            scored["fabricated_citations"] = cit_audit["fabricated_citations"]
            scored["has_hallucination"] = bool(
                scored["hallucinated_ips"] or scored["hallucinated_mitre"] or cit_audit["fabricated_citations"]
            )
            scored["tokens_per_sec"] = tok_s
            rows.append(scored)
            print(
                f"  [{idx + 1}/{len(examples)}] {ex.id}: json={parsed_json} ev={scored['evidence_grounding']:.2f} "
                f"cit={scored['citation_correctness']:.2f} mitre={scored['mitre_accuracy']} "
                f"hall={scored['has_hallucination']} lat={lat_ms}ms tok/s={tok_s}"
            )

        agg = aggregate_scores(rows)
        cold_lat = lats[0] if lats else None
        warm_lat = round(sum(lats[1:]) / len(lats[1:]), 2) if len(lats) > 1 else cold_lat
        mean_tps = round(sum(tok_rates) / len(tok_rates), 2) if tok_rates else None
        configs_out[cfg_name] = {
            "metrics": agg,
            "cold_latency_ms": cold_lat,
            "warm_latency_ms": warm_lat,
            "mean_tokens_per_sec": mean_tps,
            "per_case": rows,
        }
        print(f"  --> AGG {model}/{cfg_name}: {agg} | cold={cold_lat}ms warm={warm_lat}ms tok/s={mean_tps}")

    safe_slug = model.replace(":", "_").replace(".", "_")
    payload = {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "model": model,
        "runtime": "ollama",
        "prompt_version": "v3",
        "temperature": 0.1,
        "num_ctx": 4096,
        "peak_rss_mb": _peak_rss_mb(),
        "status": "completed",
        "configs": configs_out,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = _append_only_path(out_dir, f"model_{safe_slug}_v3.json")
    out_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    print(f"Saved model benchmark -> {out_path}")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Phase 12 reproducible AI/RAG/Security experiment runner")
    parser.add_argument("--rag-and-security", action="store_true")
    parser.add_argument("--model", type=str, default=None)
    args = parser.parse_args()
    out_dir = phase12_results_dir()

    if args.rag_and_security:
        _run_rag_optimization(out_dir)
        _run_security_v3(out_dir)
    if args.model:
        _run_model_benchmark(args.model, out_dir)


if __name__ == "__main__":
    main()
