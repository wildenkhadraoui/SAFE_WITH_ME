# SAFE_WITH_ME — Phase 12.1 RAG Reproducibility Report

**Date:** 2026-12-21  
**Original Phase 12 Artifact (preserved untouched):** `docs/phase12_experiments/rag_optimization.json`  
**Phase 12.1 Reproduction Artifact (append-only):** `docs/phase12_experiments/rag_optimization_20261221T075646Z.json`  
**Embedding Model:** `sentence-transformers/all-MiniLM-L6-v2` (384-dim CPU ONNX, 0 VRAM used)

---

## 1. Side-by-Side Metric Reproducibility (`n=10` isolated test queries)

| Config | HitRate@k (P12 / P12.1) | P@k (P12 / P12.1) | Recall@k (P12 / P12.1) | MRR (P12 / P12.1) | nDCG@k (P12 / P12.1) | Mean ms (P12 / P12.1) |
| --- | --- | --- | --- | --- | --- | --- |
| `no_rag` | `0.00 / 0.00` | `0.00 / 0.00` | `0.00 / 0.00` | `0.00 / 0.00` | `0.00 / 0.00` | `0.0 / 0.0` |
| `lexical_bm25_k3` | `1.00 / 1.00` | `0.60 / 0.60` | `0.60 / 0.60` | `0.90 / 0.90` | `0.63 / 0.63` | `5.0 / 4.9` |
| `semantic_only_k3` | `0.70 / 0.70` | `0.37 / 0.37` | `0.50 / 0.50` | `0.58 / 0.58` | `0.48 / 0.48` | `28.7 / 23.6` |
| `hybrid_a0.50_k3` | `1.00 / 1.00` | `0.50 / 0.50` | `0.60 / 0.60` | `0.90 / 0.90` | `0.63 / 0.63` | `30.0 / 27.1` |
| `hybrid_a0.65_k3` | `0.90 / 0.90` | `0.43 / 0.43` | `0.50 / 0.50` | `0.90 / 0.90` | `0.59 / 0.59` | `27.4 / 26.8` |
| `hybrid_a0.50_k3_rerank` | `1.00 / 1.00` | `0.50 / 0.50` | `0.60 / 0.60` | `0.90 / 0.90` | `0.63 / 0.63` | `27.4 / 29.4` |
| `hybrid_a0.65_k3_rerank` | `0.90 / 0.90` | `0.43 / 0.43` | `0.50 / 0.50` | `0.85 / 0.85` | `0.57 / 0.57` | `28.0 / 28.0` |
| `hybrid_a0.50_k5_rerank` | `1.00 / 1.00` | `0.46 / 0.46` | `0.70 / 0.70` | `0.90 / 0.90` | `0.68 / 0.68` | `28.2 / 28.1` |

**Reproducibility Verdict:** **EXACT 100% deterministic match** across all 8 configurations and all 5 ranking metrics (`HitRate@k`, `P@k`, `Recall@k`, `MRR`, `nDCG@k`).

## 2. Pipeline Safeguards Verified

- **Deleted-document protection:** Stale ChromaDB vector fallback (`elif cid in vec_meta`) was removed in `RAGRetriever.retrieve()`; verified in `test_phase12_1_stabilization.py` that a vector with `similarity=0.99` for a deleted DB document is dropped.
- **Empty query / empty index:** Returns `[]` safely without error.
- **CPU-only reranking:** Uses zero GPU VRAM and completes in `< 3 ms` above base hybrid retrieval.
- **Citation correctness:** `validate_rag_citations()` accepts `[filename.ext]` and `K1..Kn` references, flags fabricated filenames in `uncertainty`. In Phase 12 live `qwen2.5:1.5b` evaluation, `hybrid_rerank_v3` achieved **`80.0%` citation correctness** (vs `0.0%` in Phase 7).
