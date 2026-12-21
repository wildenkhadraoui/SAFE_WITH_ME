# SAFE_WITH_ME — RAG Architecture (Phase 5)

## 1. End-to-End Retrieval-Augmented Generation Flow

```mermaid
flowchart LR
    U["User Question / Alert"] --> Q["Query Processing"]
    Q --> E["Local CPU Embeddings (all-MiniLM-L6-v2)"]
    E --> V["ChromaDB Cosine Vector Search"]
    Q --> K["BM25-Style Keyword Search (PostgreSQL)"]
    V --> H["Hybrid Ranker (alpha * vec + (1-alpha) * kw)"]
    K --> H
    H --> T["Threshold Filtering & Deduplication"]
    T --> P["Prompt Builder (<untrusted_evidence> + <untrusted_knowledge>)"]
    P --> O["Local Ollama (qwen2.5:1.5b)"]
    O --> R["Structured Validator & Citations"]
```

## 2. Key Architectural Choices

1. **Zero GPU VRAM contention:** Embeddings run on **CPU** via `LocalMiniLMProvider` (supports `sentence-transformers` if installed, or ChromaDB's built-in `ONNXMiniLM_L6_V2` 384-dim quantized runtime with zero PyTorch overhead). Ollama retains all 6 GB VRAM on the RTX 3050 Laptop GPU.
2. **Dual persistence (PostgreSQL + ChromaDB):**
   - `knowledge_documents` & `knowledge_chunks` in PostgreSQL store authoritative metadata, SHA-256 deduplication hashes, ingestion status, and full text for BM25 keyword search.
   - Persistent **ChromaDB** (`./chroma_db`, collection `safe_with_me_kb`, cosine space) stores dense vector embeddings for semantic search.
3. **Hybrid retrieval:** Combines normalized cosine similarity and BM25 lexical score using `combined = alpha * vector_score + (1 - alpha) * keyword_score` (default `alpha = 0.65`). If the vector runtime is temporarily unavailable, it falls back cleanly to keyword search (`retrieval_mode: "keyword_fallback"`).
4. **Strict evidence & knowledge isolation:**
   - Observed database telemetry → `<untrusted_evidence>`
   - Retrieved documentation chunks → `<untrusted_knowledge>` (with closing-tag neutralization & injection detection)
   - Structured output separates `observed_evidence`, `retrieved_knowledge`, `ai_interpretation`, `uncertainty`, and `suggested_next_steps`.
5. **No autonomous remediation:** Every output enforces `human_review_required: true`.

## 3. Backend Module Structure (`backend/app/rag/`)

| File | Responsibility |
|---|---|
| `document_parser.py` | Safe validation & extraction for PDF, TXT, Markdown, DOCX, JSON, CSV; filename sanitization; size limits. |
| `chunker.py` | Paragraph/sentence-aware chunking with configurable size (`750`) and overlap (`120`), preserving page & section. |
| `embeddings.py` | Lazy-loaded CPU-safe `all-MiniLM-L6-v2` provider (`sentence-transformers` or ChromaDB ONNX). |
| `vector_store.py` | Persistent ChromaDB collection manager (upsert, delete, cosine query, metadata filter, health). |
| `retriever.py` | Semantic, keyword (BM25-style), and hybrid retrieval with deduplication & threshold filtering. |
| `service.py` | Upload ingestion, SHA-256 deduplication, controlled KB seeding, deletion, stats, and `audit_logs`. |
| `evaluator.py` | Reproducible Precision@K, Hit Rate, MRR, context keyword coverage, and citation correctness evaluation. |

## 4. Security Boundaries

- Full authentication and RBAC are **not yet implemented** in Phases 0–5; keep deployment restricted to `127.0.0.1` / localhost.
- Optional `AI_OPTIONAL_API_KEY` header gating protects write/AI/RAG mutation endpoints via `hmac.compare_digest`.
- File uploads enforce extension allowlists, size limits (`RAG_MAX_UPLOAD_MB`), and path-traversal sanitization.
