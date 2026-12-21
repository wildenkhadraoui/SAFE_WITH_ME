# SAFE_WITH_ME — Phase 12.1 AI Configuration Audit

**Date:** 2026-12-21  
**Scope:** Actual runtime code-path inspection of `Settings`, `prompt_templates.py`, `prompt_v2.py`, `prompt_v3.py`, `ai_service.py`, `response_validator.py`, `rag/service.py`, and `rag/retriever.py`.

---

## 1. Configuration Audit Before vs After Phase 12.1

| Setting / Behavior | Before Phase 12.1 (Actual Code) | After Phase 12.1 | Status |
| --- | --- | --- | --- |
| Local model (`base_model_name`) | `qwen2.5:1.5b` | `qwen2.5:1.5b` | **PASS** |
| Production system prompt (`SOC_SYSTEM_PROMPT`) | **v1 text** (did not match recommended v2 rules) | **Compact v2 rules** (zero fabrication, exact `[filename]`, passive data, data origin; **no** v3 `"exact_filename.md"` placeholder) | **FIXED & PASS** |
| RAG mode | `hybrid` | `hybrid` | **PASS** |
| Hybrid alpha (`rag_hybrid_alpha`) | `0.50` | `0.50` | **PASS** |
| RAG top-k (`rag_top_k`) | `3` (hardcoded `top_k=3` in `analyze_alert`) | `3` (now reads `self.settings.rag_top_k`) | **FIXED & PASS** |
| Deterministic reranking (`rag_rerank_enabled`) | **Default `False`** in `RAGRetriever.retrieve` & not wired in `RAGService.search` | **`rag_rerank_enabled: bool = True`** wired through `Settings` → `RAGService.search` → `RAGRetriever.retrieve` (also synced in `.env.example` & `docker-compose.yml`) | **FIXED & PASS** |
| Deleted-document stale-vector guard | **Fallback to `vec_meta`** allowed stale ChromaDB vectors to survive deletion | **Strict DB-authoritative filter** (`else: continue` drops non-indexed/deleted chunks) | **FIXED & PASS** |
| Server-side citation audit (`validate_rag_citations`) | Enabled in `AIService._run_and_persist()` | Enabled (flags unverified filenames in `uncertainty`) | **PASS** |
| Server-side MITRE validation (`validate_emitted_mitre_ids`) | Enabled in `AIService._run_and_persist()` | Enabled (flags unverified IDs in `uncertainty`) | **PASS** |
| Autonomous response (`enable_autonomous_response`) | `False` (`response_simulation_mode=True`) | `False` (`response_simulation_mode=True`) | **PASS** |

## 2. Structured Output & Uncertainty Safeguards

- `StructuredAIResponse` keeps `observed_evidence`, `retrieved_knowledge`, `ai_interpretation`, `uncertainty`, `suggested_next_steps`, `alternative_explanations`, `confidence_level`, `evidence_sufficient`, and `human_review_required=True` strictly separated.
- Fallback mode (`OllamaError` or `AI_ENABLED=false`) returns observed DB evidence only with zero fabricated interpretation.
- `prompt_v3.py` remains preserved solely as an opt-in research template; production `AIService` uses the compact v2 system prompt.
