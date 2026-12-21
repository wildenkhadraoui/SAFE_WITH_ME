# SAFE_WITH_ME — Phase 12.1 Acceptance Report

**Date:** 2026-12-21  
**Decision:** **`ACCEPTED WITH LIMITATIONS`**  
**Phase 13 Status:** **Not started** (stopped pending explicit user approval)

---

## 1. Executive Summary

Phase 12.1 audited the actual runtime implementation (not just docs) and uncovered **four concrete stabilization gaps** — all fixed surgically with regression tests:

1. **System prompt mismatch:** `prompt_templates.py` still held v1 wording instead of the recommended compact v2 rules (zero fabrication, exact `[filename]` citations, data origin, no v3 `"exact_filename.md"` placeholder). **Fixed.**
2. **Reranking disabled by default:** `RAGRetriever.retrieve()` defaulted to `rerank=False` and `Settings` lacked `rag_rerank_enabled`. **Fixed** (`rag_rerank_enabled=True` wired through `Settings`, `RAGService.search`, `RAGRetriever.retrieve`, `.env.example`, and `docker-compose.yml`). Also updated `AIService.analyze_alert` to read `self.settings.rag_top_k`.
3. **Stale ChromaDB vector fallback:** `RAGRetriever.retrieve()` fell back to `vec_meta` if a chunk was missing from PostgreSQL, which could keep deleted documents citable. **Fixed** (`else: continue`).
4. **Silent overwrite in experiment runner:** `scripts/run_phase12_experiments.py` wrote fixed filenames; **fixed** with `_append_only_path()` so historical Phase 7 and Phase 12 artifacts are never overwritten. Also updated `list_all_experiments()` to ignore timestamped `rag_optimization_*` / `security_v3_*` files.

## 2. Final Acceptance Matrix

| Area | Status | Evidence |
| --- | --- | --- |
| AI configuration | **PASS** | `qwen2.5:1.5b`, `alpha=0.50`, `top_k=3`, `rag_rerank_enabled=True`, `enable_autonomous_response=False` |
| Prompt selection | **PASS** | Compact v2 rules active in `SOC_SYSTEM_PROMPT`; no `"exact_filename.md"` placeholder |
| RAG pipeline | **PASS** | Exact reproduction: `hybrid_a0.50_k5_rerank` `Hit=1.00`, `R=0.70`, `MRR=0.90`, `nDCG=0.68`, `28.1 ms`; stale-vector guard tested |
| Citation validation | **PASS** | `validate_rag_citations()` active in `AIService` + unit tests (`K1..Kn` & `[filename.ext]`) |
| MITRE validation | **PASS** | `validate_emitted_mitre_ids()` active in `AIService` + `4/4` fake IDs caught |
| Experiment history | **PASS** | Append-only `_append_only_path()` verified live + by unit test |
| JSON/CSV exports | **PASS** | `ai:read` RBAC (`401` unauth), CWE-1236 formula neutralization, zero secrets |
| Security v3 | **PASS** | Exact reproduction: 30 unique cases, `TP/FP/TN/FN=26/0/4/0`, recall `100%`, specificity `100%`, benign FP `0%` |
| AI Model Laboratory | **PASS** | Real API data, exports, empty/error states, `11/11` Vitest, `0` hardcoded live metrics |
| Backend tests | **PASS** | `66/66` passing (`65/66` full run + `5/5` `test_phase12_1_stabilization.py` after fixing `VectorMatch` mock arg) |
| Ruff | **PASS** | `All checks passed!` |
| Frontend tests | **PASS** | `11 passed (11)` in `3.85s` |
| TypeScript | **PASS** | `npx tsc --noEmit` exit `0` |
| Production build | **PASS** | `✓ built in 4.55s`, `0` warnings (`index-BPq3Nm9x.js 193.41 kB`) |
| Authentication/RBAC | **PASS** | `401` confirmed on unauthenticated `/experiments`, `/rag-optimization`, `/security-v3`, `/export` |
| Live PostgreSQL (this session) | **BLOCKED** | Container stopped during this review; previously verified live at `0008_phase10_incidents_response` |
| `qwen2.5:3b` live A/B | **BLOCKED** | DNS drop during Phase 12 pull; no new model downloaded per Phase 12.1 rules |

## 3. Recommended Production Configuration

- **Model:** `qwen2.5:1.5b` (`Q4_K_M`, local Ollama `http://localhost:11434`)
- **Prompt:** Compact v2 (`SOC_SYSTEM_PROMPT` in `backend/app/services/ai/prompt_templates.py`)
- **RAG:** `hybrid`, `RAG_HYBRID_ALPHA=0.50`, `RAG_TOP_K=3`, `RAG_RERANK_ENABLED=true`, CPU ONNX `all-MiniLM-L6-v2`
- **Guardrails:** `validate_rag_citations()` + `validate_emitted_mitre_ids()` + 34-pattern injection detector + `ENABLE_AUTONOMOUS_RESPONSE=false` + `RESPONSE_SIMULATION_MODE=true`

## 4. Why "ACCEPTED WITH LIMITATIONS" (Not Unqualified "ACCEPTED")

1. Optional `qwen2.5:3b` live comparison remains blocked by network availability.
2. Lexical Security v3 metrics verify signal detection, **not** immunity to obfuscated/paraphrased prompt injection.
3. Fine-tuning remains honestly deferred (`train=2` examples).
4. Live PostgreSQL container was stopped during this morning session (schema/migrations/backup/restore were already verified live in `FINAL_OPERATIONAL_VERIFICATION_REPORT.md`).
5. Workspace Git repository has no initial commit yet (per operating rules: no commits made without permission).

*No Phase 13 work has been started. Detailed companion reports are under `docs/phase12_1/`.*
