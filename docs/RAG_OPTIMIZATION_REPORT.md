# SAFE_WITH_ME — RAG Optimization Report (Phase 12)

**Date:** 2026-12-21  
**Artifact:** [rag_optimization.json](phase12_experiments/rag_optimization.json)  
**Embedding Model:** `sentence-transformers/all-MiniLM-L6-v2` (384-dim CPU ONNX — leaves full 6 GB VRAM for Ollama)  
**Vector Store:** Persistent ChromaDB (`ignore_cleanup_errors=True` for Windows mmap)  
**Evaluation Queries:** `n=10` isolated `test` queries from `training/dataset/ai_eval_v1.jsonl` with verified `expected_doc_sources`

---

## 1. Controlled Retrieval Sweep Results

| Config | Mode | top_k | alpha | Rerank | HitRate@k | P@k | Recall@k | MRR | nDCG@k | Mean Latency |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `no_rag` | none | 0 | 0.00 | No | 0.00 | 0.00 | 0.00 | 0.000 | 0.000 | 0.0 ms |
| `lexical_bm25_k3` | keyword | 3 | 0.00 | No | **1.00** | **0.60** | 0.60 | **0.900** | 0.630 | **5.0 ms** |
| `semantic_only_k3` | semantic | 3 | 1.00 | No | 0.70 | 0.37 | 0.50 | 0.580 | 0.480 | 28.7 ms |
| `hybrid_a0.50_k3` | hybrid | 3 | 0.50 | No | **1.00** | 0.50 | 0.60 | **0.900** | 0.630 | 30.0 ms |
| `hybrid_a0.65_k3` | hybrid | 3 | 0.65 | No | 0.90 | 0.43 | 0.50 | **0.900** | 0.590 | 27.4 ms |
| `hybrid_a0.50_k3_rerank` | hybrid | 3 | 0.50 | **Yes** | **1.00** | 0.50 | 0.60 | **0.900** | 0.630 | 27.4 ms |
| `hybrid_a0.65_k3_rerank` | hybrid | 3 | 0.65 | **Yes** | 0.90 | 0.43 | 0.50 | 0.850 | 0.570 | 28.0 ms |
| `hybrid_a0.50_k5_rerank` | hybrid | 5 | 0.50 | **Yes** | **1.00** | 0.46 | **0.70** | **0.900** | **0.680** | 28.2 ms |

## 2. Engineering Improvements Added

1. **Query Normalization (`normalize_query`):** Strips ASCII control characters, tabs, and whitespace noise before embedding and BM25 tokenization.
2. **Lightweight Deterministic Reranker (`_rerank_chunks`):** Combines base retrieval score (60%) + query body coverage (20%) + title/section/filename coverage (20%) + exact MITRE technique ID bonus (`+0.25`). Zero extra model download or VRAM cost.
3. **IR Metrics (`backend/app/ai_eval/phase12.py`):** Added binary-relevance `nDCG@k`, `Recall@k`, and `MRR`.
4. **Enhanced Citation Validation (`validate_rag_citations`):** Accepts both `[filename.ext]` and `K1..Kn` references, plus explicit `citations` list; flags fabricated filenames not present in retrieved chunks inside `AIService`.

## 3. Analysis & Production Default Decision

- **Why `alpha=0.50` beats `alpha=0.65`:** Lowering vector weight from `0.65` → `0.50` lifted HitRate from `0.90` → `1.00` and Recall@3 from `0.50` → `0.60` because SOC queries contain exact identifiers (MITRE IDs, rule keys, Event IDs) where BM25 excels.
- **Why `k=3` vs `k=5`:** `hybrid_a0.50_k5_rerank` achieved the highest **Recall (`0.70`)** and **nDCG (`0.68`)** with only `0.8 ms` overhead over `k=3`, but consumes more context window for small 1.5B models. Production defaults remain conservatively at `RAG_TOP_K=3`, `RAG_HYBRID_ALPHA=0.50` (already synced in Phase 11) with optional `rerank=True` for caller-controlled experiments.
- **Latency:** Retrieval takes `5–30 ms` on CPU — negligible (< 0.5%) compared to `~6,000–6,800 ms` local LLM generation latency.
