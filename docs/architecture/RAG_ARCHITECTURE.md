# SAFE_WITH_ME — RAG Architecture

**Vector Store:** Embedded local ChromaDB `1.5.9` (`PersistentClient`, collection `safe_with_me_kb`, volume `chroma_data`)  
**Embedding Model:** Cached CPU ONNX `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions, zero PyTorch, zero GPU VRAM contention with Ollama; volume `onnx_cache ~80M`)  
**Retrieval Defaults:** `mode=hybrid`, `RAG_HYBRID_ALPHA=0.50`, `RAG_TOP_K=3`, `RAG_MIN_SCORE=0.20`, `RAG_RERANK_ENABLED=true`

## 1. RAG Retrieval Pipeline (Diagram 6)

```mermaid
flowchart LR
    Q["User Query"] --> NORM["normalize_query()"]
    NORM --> LEX["Lexical Keyword Search (PostgreSQL Chunks)"]
    NORM --> EMB["CPU ONNX all-MiniLM-L6-v2 Embedding"]
    EMB --> VEC["ChromaDB Similarity Search (PersistentClient)"]
    LEX --> HYB["Hybrid Fusion (alpha = 0.50) + Deleted-Doc Filter"]
    VEC --> HYB
    HYB --> RERANK["Deterministic Lightweight Reranker (MITRE & Header Boost)"]
    RERANK --> TOPK["Top-K Unique Chunks + Source Metadata"]
    TOPK --> ISO["Untrusted Knowledge Tag Isolation"]
    ISO --> LLM["Qwen2.5:1.5B via Ollama"]
    LLM --> CITE["Server-Side Citation Verification (Drop/Flag Fabricated Refs)"]
```

## 2. Key Safeguards

- **Deleted-Document Exclusion:** Stale ChromaDB vector metadata for deleted documents is filtered out server-side (fixed in Phase 12.1) so deleted files never resurface as valid citations.
- **Upload Security:** Extension allowlist (PDF, TXT, MD, DOCX, JSON, CSV), bounded streaming read (`HTTP 413` above `15 MB`), SHA-256 deduplication, filename sanitization.
- **Zero External Server Exposure:** ChromaDB runs embedded inside the backend process — never exposed as an HTTP server.
