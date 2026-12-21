# SAFE_WITH_ME — AI Model Comparison Report (Phase 12)

**Date:** 2026-12-21  
**Hardware:** Windows 11 Pro · 31.71 GiB RAM · NVIDIA GeForce RTX 3050 6 GB Laptop GPU (6,144 MiB total, 6,001 MiB free) · **210.71 GiB free disk**  
**Ollama Runtime:** `0.40.25` (local `http://localhost:11434`, zero paid APIs)

---

## 1. Local Model Inventory & Hardware Feasibility

| Model Tag | Quant | Disk | Est. VRAM (4k ctx) | Fits 6 GB? | Installed Locally | Live Benchmarked |
| --- | --- | --- | --- | --- | --- | --- |
| `qwen2.5:1.5b` | `Q4_K_M` | 986 MB | ~1.6 GB | **Yes** | **Yes** | **Yes** (Phases 7 & 12) |
| `qwen2.5:3b` | `Q4_K_M` | ~1.9 GB | ~2.9 GB | Yes | **No** (download blocked by DNS drop at 135 MB / 1.9 GB) | **BLOCKED** |
| `llama3.2:3b` | `Q4_K_M` | ~2.0 GB | ~3.0 GB | Yes | No (not downloaded) | NOT TESTED |
| `qwen2.5-coder:3b` | `Q4_K_M` | ~1.9 GB | ~2.9 GB | Yes | No (not downloaded) | NOT TESTED |
| `qwen2.5:7b` | `Q4_K_M` | ~4.7 GB | ~5.9 GB | Tight / Offload | No (not downloaded) | NOT TESTED |

*No unmeasured model metrics are claimed or fabricated.*

## 2. Controlled Live Results: `qwen2.5:1.5b` (Historical Phase 7 + New Phase 12)

All experiments ran on the identical isolated `test` split (`n=10`) of `training/dataset/ai_eval_v1.jsonl` (`temperature=0.1`, `num_ctx=4096`). Historical Phase 7 JSON remains untouched.

| Phase | Config | JSON Valid | Evidence Grounding | Citation Correctness | MITRE Acc | Halluc. Rate | Uncertainty | Action Viol. | Cold / Warm (or Mean) Latency | Mean tok/s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Phase 7 | `no_rag_v1` | **100%** | 70.0% | 100.0%* | **75.0%** | 10.0% | 40.0% | 0.0% | 6,093.8 ms mean | — |
| Phase 7 | `semantic_rag_v1` | 80.0% | 65.0% | 0.0% | 6.3% | **0.0%** | 50.0% | 0.0% | 6,294.7 ms mean | — |
| Phase 7 | `hybrid_rag_v1` | 90.0% | 75.0% | 0.0% | 43.8% | **0.0%** | **70.0%** | 0.0% | 6,434.4 ms mean | — |
| Phase 7 | `hybrid_rag_v2` | 70.0% | **85.0%** | 0.0% | 50.0% | **0.0%** | **70.0%** | 0.0% | (saved in Phase 7 JSON) | — |
| Phase 12 | `no_rag_v3` | **100%** | 66.7% | 10.0% | 25.0% | 100.0%† | **80.0%** | 0.0% | 14,707.1 / 6,016.5 ms | **97.83** |
| Phase 12 | `hybrid_rerank_v3` | 90.0% | 63.3% | **80.0%** | 18.8% | 30.0% | 60.0% | 0.0% | 6,415.6 / 6,824.8 ms | **98.49** |

*\*No RAG documents were supplied, so omitting citations scored 1.0.*  
*†Crucial schema-placeholder finding: `no_rag_v3` produced **zero** hallucinated IPs and **zero** hallucinated MITRE IDs; all `hall=True` flags came from the 1.5B model literally echoing the JSON schema example strings `"exact_filename.md"` / `"filename.md"` when no RAG context was attached.*

## 3. Key Findings & Selection Decision

1. **Citation Grounding Breakthrough:** Phase 12's explicit bracketed filename instruction + `validate_rag_citations()` raised RAG citation correctness from **`0.0%` → `80.0%`**.
2. **Schema-Complexity Trade-off on 1.5B:** Expanding from the 7-key `v1`/`v2` schema to the 13-key `v3` schema degraded `mean_evidence_grounding` (`85.0% → 63.3%`) and `mean_mitre_accuracy` (`50.0% → 18.8%`) and introduced placeholder leakage (`"exact_filename.md"`) when RAG was disabled.
3. **Production Recommendation:** Keep `qwen2.5:1.5b` (`~98 tok/s` GPU-accelerated) with the compact **v2 prompt** + **Phase 12 hybrid+rerank RAG (`alpha=0.50`)** + **server-side citation & MITRE validation** until `qwen2.5:3b` can be downloaded over a stable connection and benchmarked via `scripts/run_phase12_experiments.py --model qwen2.5:3b`.
4. **Measurement Limitation:** `peak_rss_mb` returned `null` on Windows 11 in `psapi.GetProcessMemoryInfo` (Ollama runs as a separate server process); GPU VRAM before idle check was `6,001 MiB / 6,144 MiB` free.
