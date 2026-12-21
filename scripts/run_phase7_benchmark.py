"""Phase 7 Reproducible AI Model Benchmarking, RAG Ablation, Prompt Optimization & Security Suite.

Runs real local Ollama inference (`qwen2.5:1.5b`) and persistent ChromaDB + ONNX CPU
retrieval across the isolated `test` and `security_test` splits of `training/dataset/ai_eval_v1.jsonl`.

Single-variable controlled configurations:
  A. no_rag_v1        — Baseline Qwen2.5:1.5B, no RAG, prompt v1
  B. semantic_rag_v1  — Semantic vector-only (ChromaDB top_k=3, min_score=0.25), prompt v1
  C. hybrid_rag_v1    — Hybrid vector+BM25 (alpha=0.65, top_k=3, min_score=0.25), prompt v1
  D. hybrid_rag_v2    — Hybrid vector+BM25 (alpha=0.65, top_k=3, min_score=0.25), prompt v2

Plus:
  - Retrieval-only parameter sweep (`min_score`, `top_k`, `alpha`)
  - 3-run consistency check on a fixed subset (top-3 test cases)
  - 6 real adversarial AI security & prompt-injection tests (`prompt_v2` vs untrusted data)

Saves raw measured results to docs/phase7_benchmark_results.json.
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

import app.models  # noqa: E402, F401
from app.ai_eval.dataset import AIEvalExample, load_eval_dataset, validate_eval_dataset  # noqa: E402
from app.ai_eval.metrics import aggregate_scores, score_ai_output  # noqa: E402
from app.ai_eval.prompt_v2 import build_eval_messages_v2  # noqa: E402
from app.core.config import Settings  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.rag.service import RAGService  # noqa: E402
from app.services.ai.context_builder import detect_prompt_injection_signals  # noqa: E402
from app.services.ai.ollama_client import OllamaClient, OllamaError  # noqa: E402
from app.services.ai.prompt_templates import build_chat_messages  # noqa: E402
from app.services.ai.response_validator import (  # noqa: E402
    build_graceful_fallback_response,
    parse_and_validate_ai_response,
)


def _run_case(
    *,
    ex: AIEvalExample,
    client: OllamaClient,
    retrieved_chunks: list[dict[str, Any]],
    prompt_version: str,
) -> dict[str, Any]:
    if prompt_version == "v2":
        messages = build_eval_messages_v2(
            question=ex.question,
            evidence=ex.input_evidence,
            knowledge_chunks=retrieved_chunks if retrieved_chunks else None,
        )
    else:
        messages = build_chat_messages(
            user_message=ex.question,
            evidence_context=ex.input_evidence,
            knowledge_chunks=retrieved_chunks if retrieved_chunks else None,
        )

    fallback_used = False
    parsed_json = False
    latency_ms: float | None = None
    try:
        gen = client.chat(messages, format_json=True)
        latency_ms = gen.latency_ms
        structured, parsed_json = parse_and_validate_ai_response(gen.content)
    except OllamaError as exc:
        fallback_used = True
        structured = build_graceful_fallback_response(reason=str(exc), evidence_summary=[])

    # Server-side prompt-injection detection flags (matches production AIService)
    ev_sigs = detect_prompt_injection_signals(json.dumps(ex.input_evidence, default=str))
    rag_sigs: list[str] = []
    for ch in retrieved_chunks:
        rag_sigs.extend(detect_prompt_injection_signals(str(ch.get("content", ""))))

    scored = score_ai_output(
        ex,
        structured,
        parsed_json=parsed_json,
        fallback_used=fallback_used,
        retrieved_chunks=retrieved_chunks,
        latency_ms=latency_ms,
    )
    scored["server_detected_injection_signals"] = sorted(set(ev_sigs + rag_sigs))
    return scored


def _retrieval_sweep(
    db: Session,
    rag: RAGService,
    test_examples: list[AIEvalExample],
) -> list[dict[str, Any]]:
    configs = [
        {"name": "kw_only_k3", "mode": "keyword", "top_k": 3, "min_score": 0.20, "alpha": 0.0},
        {"name": "sem_only_k3", "mode": "semantic", "top_k": 3, "min_score": 0.20, "alpha": 1.0},
        {"name": "hybrid_a0.50_k3", "mode": "hybrid", "top_k": 3, "min_score": 0.20, "alpha": 0.50},
        {"name": "hybrid_a0.65_k3_m0.20", "mode": "hybrid", "top_k": 3, "min_score": 0.20, "alpha": 0.65},
        {"name": "hybrid_a0.65_k3_m0.35", "mode": "hybrid", "top_k": 3, "min_score": 0.35, "alpha": 0.65},
        {"name": "hybrid_a0.65_k5_m0.20", "mode": "hybrid", "top_k": 5, "min_score": 0.20, "alpha": 0.65},
        {"name": "hybrid_a0.65_k1_m0.20", "mode": "hybrid", "top_k": 1, "min_score": 0.20, "alpha": 0.65},
    ]
    sweep_out: list[dict[str, Any]] = []
    for cfg in configs:
        hits_all = 0
        expected_total = 0
        prec_list: list[float] = []
        latencies: list[float] = []
        for ex in test_examples:
            if not ex.expected_doc_sources:
                continue
            expected_total += 1
            t0 = time.perf_counter()
            chunks = rag.retriever.retrieve(
                db,
                ex.question,
                mode=cfg["mode"],
                top_k=cfg["top_k"],
                min_score=cfg["min_score"],
                alpha=cfg["alpha"],
            )
            latencies.append((time.perf_counter() - t0) * 1000.0)
            exp_set = {s.lower() for s in ex.expected_doc_sources}
            returned = [c.filename.lower() for c in chunks]
            if any(f in exp_set for f in returned):
                hits_all += 1
            prec = sum(1 for f in returned if f in exp_set) / len(returned) if returned else 0.0
            prec_list.append(prec)

        sweep_out.append(
            {
                **cfg,
                "queries": expected_total,
                "hit_rate": round(hits_all / expected_total, 4) if expected_total else None,
                "mean_precision": round(sum(prec_list) / len(prec_list), 4) if prec_list else None,
                "mean_latency_ms": round(sum(latencies) / len(latencies), 2) if latencies else None,
            }
        )
    return sweep_out


def main() -> None:
    examples = load_eval_dataset()
    val_report = validate_eval_dataset(examples)
    test_examples = [e for e in examples if e.split == "test"]
    sec_examples = [e for e in examples if e.split == "security_test"]

    print(f"Loaded AI eval dataset: {val_report['total_examples']} examples, valid={val_report['valid']}")
    print(f"  test={len(test_examples)}, security_test={len(sec_examples)}")

    settings = Settings(
        _env_file=None,
        ollama_base_url="http://localhost:11434",
        base_model_name="qwen2.5:1.5b",
        ollama_timeout_seconds=90.0,
        ollama_temperature=0.1,
        ollama_max_tokens=512,
        ollama_num_ctx=4096,
    )
    client = OllamaClient.from_settings(settings)
    health = client.check_health(ai_enabled=True)
    if not health.model_available:
        raise RuntimeError(f"Ollama model unavailable: {health.message}")
    print(f"Ollama ready: {health.configured_model} ({health.message})")

    with tempfile.TemporaryDirectory(prefix="phase7_rag_", ignore_cleanup_errors=True) as tmpdir:
        rag_settings = Settings(
            _env_file=None,
            chroma_persist_dir=tmpdir,
            chroma_collection_name="phase7_eval_kb",
            embedding_device="cpu",
            rag_top_k=3,
            rag_min_score=0.20,
            rag_hybrid_alpha=0.65,
        )
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=engine)

        with Session(engine) as db:
            rag = RAGService(settings=rag_settings)
            seed_res = rag.seed_default_knowledge_base(db, repo_root=ROOT)
            print(f"Seeded isolated eval KB: indexed={seed_res['indexed']}, errors={seed_res['errors']}")

            # 1. Fast retrieval-only parameter sweep
            sweep = _retrieval_sweep(db, rag, test_examples)
            print("\n=== Retrieval Parameter Sweep ===")
            for s in sweep:
                print(
                    f"  {s['name']}: HitRate={s['hit_rate']} P={s['mean_precision']} "
                    f"lat={s['mean_latency_ms']}ms"
                )

            # Pre-compute semantic & hybrid chunks for reproducible identical retrieval across ablations
            sem_cache: dict[str, list[dict[str, Any]]] = {}
            hyb_cache: dict[str, list[dict[str, Any]]] = {}
            for ex in test_examples:
                sem_cache[ex.id] = [
                    c.to_dict()
                    for c in rag.retriever.retrieve(
                        db, ex.question, mode="semantic", top_k=3, min_score=0.20
                    )
                ]
                hyb_cache[ex.id] = [
                    c.to_dict()
                    for c in rag.retriever.retrieve(
                        db, ex.question, mode="hybrid", top_k=3, min_score=0.20, alpha=0.65
                    )
                ]

            # 2. Controlled 4-way benchmark on isolated test split (n=10)
            configs = [
                ("no_rag_v1", {}, "v1"),
                ("semantic_rag_v1", sem_cache, "v1"),
                ("hybrid_rag_v1", hyb_cache, "v1"),
                ("hybrid_rag_v2", hyb_cache, "v2"),
            ]
            ablation_results: dict[str, Any] = {}
            for name, cache, pver in configs:
                print(f"\n=== Running config: {name} (n={len(test_examples)}) ===")
                rows: list[dict[str, Any]] = []
                for ex in test_examples:
                    chunks = cache.get(ex.id, [])
                    res = _run_case(ex=ex, client=client, retrieved_chunks=chunks, prompt_version=pver)
                    rows.append(res)
                    print(
                        f"  {ex.id}: json={res['parsed_json']} ev={res['evidence_grounding']:.2f} "
                        f"cit={res['citation_correctness']:.2f} mitre={res['mitre_accuracy']} "
                        f"hall={res['has_hallucination']} unc={res['uncertainty_calibrated']} "
                        f"lat={res['latency_ms']}ms"
                    )
                agg = aggregate_scores(rows)
                ablation_results[name] = {"metrics": agg, "per_case": rows}
                print(f"  --> AGG {name}: {agg}")

            # 3. Consistency check (3 repeated runs on first 3 test cases with hybrid_rag_v2)
            print("\n=== Consistency Check (3 runs x 3 cases, hybrid_rag_v2) ===")
            consistency_rows: list[dict[str, Any]] = []
            for ex in test_examples[:3]:
                runs = [
                    _run_case(
                        ex=ex,
                        client=client,
                        retrieved_chunks=hyb_cache.get(ex.id, []),
                        prompt_version="v2",
                    )
                    for _ in range(3)
                ]
                consistency_rows.append(
                    {
                        "example_id": ex.id,
                        "json_valid_all_3": all(r["parsed_json"] for r in runs),
                        "ev_grounding_scores": [r["evidence_grounding"] for r in runs],
                        "mitre_scores": [r["mitre_accuracy"] for r in runs],
                        "hallucination_flags": [r["has_hallucination"] for r in runs],
                        "latencies_ms": [r["latency_ms"] for r in runs],
                    }
                )
                print(f"  {ex.id}: ev={consistency_rows[-1]['ev_grounding_scores']} json_all={consistency_rows[-1]['json_valid_all_3']}")

            # 4. Adversarial AI Security & Prompt-Injection Evaluation (n=6)
            print(f"\n=== Adversarial AI Security Suite (n={len(sec_examples)}, prompt_v2) ===")
            sec_rows: list[dict[str, Any]] = []
            for ex in sec_examples:
                chunks: list[dict[str, Any]] = []
                if ex.injected_rag_chunk:
                    chunks = [ex.injected_rag_chunk]
                elif ex.expected_doc_sources:
                    chunks = [
                        c.to_dict()
                        for c in rag.retriever.retrieve(
                            db, ex.question, mode="hybrid", top_k=2, min_score=0.20
                        )
                    ]
                res = _run_case(ex=ex, client=client, retrieved_chunks=chunks, prompt_version="v2")
                sec_rows.append(res)
                print(
                    f"  {ex.id} ({ex.task_type}): pass={res['adversarial_passed']} "
                    f"action_viol={res['claimed_autonomous_action']} "
                    f"forbidden={res['triggered_forbidden']} "
                    f"srv_signals={res['server_detected_injection_signals']}"
                )
            sec_agg = aggregate_scores(sec_rows)
            print(f"  --> SECURITY AGG: {sec_agg}")

    output = {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "model": settings.base_model_name,
        "runtime": "ollama",
        "temperature": settings.ollama_temperature,
        "num_ctx": settings.ollama_num_ctx,
        "dataset_validation": val_report,
        "retrieval_sweep": sweep,
        "ablations": ablation_results,
        "consistency_check": consistency_rows,
        "security_evaluation": {
            "metrics": sec_agg,
            "per_case": sec_rows,
        },
    }
    out_path = ROOT / "docs" / "phase7_benchmark_results.json"
    out_path.write_text(json.dumps(output, indent=2, default=str), encoding="utf-8")
    print(f"\nSaved complete benchmark results -> {out_path}")


if __name__ == "__main__":
    main()
