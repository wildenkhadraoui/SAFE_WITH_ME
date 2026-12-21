# SAFE_WITH_ME — Embedding Model Guide

## 1. Selected Model & Hardware Rationale

- **Model family:** `all-MiniLM-L6-v2` (384-dimensional normalized embeddings)
- **Execution device:** **CPU (`EMBEDDING_DEVICE=cpu`)**
- **Why this choice fits your hardware (Windows 11, 32 GB RAM, RTX 3050 6 GB VRAM):**
  - Preserves **100% of the 6 GB GPU VRAM** for Ollama (`qwen2.5:1.5b`).
  - Fast CPU inference for small-to-medium defensive cybersecurity knowledge bases.
  - Zero cloud API keys or external billing.

## 2. Dual-Backend Support (`LocalMiniLMProvider`)

1. **Direct ONNX Runtime (`all-MiniLM-L6-v2`, `CPUExecutionProvider`) — active verified default:** Uses the cached, SHA-256–verified `all-MiniLM-L6-v2` ONNX model (`90.4 MB`, `384`-dim) directly via `onnxruntime` + `tokenizers` (compatible with both `tokenizers >= 1.0` `compile()` API and legacy `< 1.0`). Zero PyTorch overhead and zero GPU VRAM consumed.
2. **`sentence-transformers` (optional):** Automatically used if installed in `backend/.venv`, enabling custom Hugging Face embedding models via `EMBEDDING_MODEL_NAME`.
3. **ChromaDB `ONNXMiniLM_L6_V2` fallback:** Retained if the local cache has not yet been populated.

> **Root cause resolved:** `chromadb 1.5.9` installs `tokenizers 1.0.0`, which removed `Tokenizer.enable_truncation()` / `Tokenizer.encode()`. `LocalMiniLMProvider` handles the new `tokenizers 1.0.0` `compile()` API directly, verified with `28/28` passing Pytest tests and real hybrid evaluation (`P@5 = 0.9714`, `MRR = 1.0`, `Context KW = 1.0`).

## 3. Configuration (`.env`)

```env
RAG_ENABLED=true
CHROMA_PERSIST_DIR=./chroma_db
CHROMA_COLLECTION_NAME=safe_with_me_kb
EMBEDDING_MODEL_NAME=sentence-transformers/all-MiniLM-L6-v2
EMBEDDING_DEVICE=cpu
RAG_CHUNK_SIZE=750
RAG_CHUNK_OVERLAP=120
RAG_TOP_K=5
RAG_MIN_SCORE=0.20
RAG_HYBRID_ALPHA=0.65
```
