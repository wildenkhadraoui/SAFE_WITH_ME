# SAFE_WITH_ME — RAG Evaluation Summary

Historical evidence: [RAG_EVALUATION.md](../RAG_EVALUATION.md), [RAG_OPTIMIZATION_REPORT.md](../RAG_OPTIMIZATION_REPORT.md), [rag_optimization_20261221T075646Z.json](../phase12_experiments/rag_optimization_20261221T075646Z.json).

- **Phase 5 Hybrid Evaluation (`top-k=5`, real Ollama):** `P@5=0.9714`, `Hit@5=1.0`, `MRR=1.0`, `Context KW=1.0`, `Citation=1.0`, `0/7` fallbacks.
- **Phase 12 / 12.1 Reproducible Sweep (`hybrid_a0.50_k5_rerank`):**
  - `HitRate@5 = 1.00`
  - `Recall@5 = 0.70`
  - `MRR = 0.90`
  - `nDCG@5 = 0.68`
  - Median retrieval latency: **`28.1 ms`** (local CPU ONNX + ChromaDB, zero GPU VRAM used)
- **Production Runtime Defaults:** `RAG_HYBRID_ALPHA=0.50`, `RAG_TOP_K=3`, `RAG_RERANK_ENABLED=true`, stale deleted-document vector fallback removed.
