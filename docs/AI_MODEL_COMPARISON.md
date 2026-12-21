# SAFE_WITH_ME — Local Ollama Model Comparison (RTX 3050 6 GB VRAM)

**Host Hardware Verified:**
- **GPU:** NVIDIA GeForce RTX 3050 6GB Laptop GPU (`6,144 MiB` total VRAM, `6,001 MiB` free)
- **RAM:** `31.71 GiB` DDR5/DDR4
- **CPU:** 12th Gen Intel Core i5-12450HX (8P/12T)
- **Disk Free:** `~215 GiB`
- **Active Installed Runtime:** Ollama (`http://localhost:11434`) with **`qwen2.5:1.5b`** (`Q4_K_M`, `986 MB`, `32k` max context)

> **Important:** Per Phase 7 rules, **no additional large models were downloaded automatically** without explicit approval. Only `qwen2.5:1.5b` is benchmarked live; remaining entries document verified architecture/hardware specs and expected trade-offs.

| Model Tag | Params | Quant | Disk Size | Est. VRAM (4k ctx) | Max Ctx | Fits 6 GB VRAM | Installed | Benchmarked Live | Recommendation |
|---|---|---|---:|---:|---:|:---:|:---:|:---:|---|
| **`qwen2.5:1.5b`** | 1.5B | `Q4_K_M` | 0.99 GB | ~1.6 GB | 32k | **Yes** | **Yes** | **Yes** | **Active baseline** — fastest local latency, clean JSON mode, ample VRAM headroom. |
| `qwen2.5:3b` | 3.0B | `Q4_K_M` | ~1.9 GB | ~2.9 GB | 32k | **Yes** | No | No | **Best next A/B candidate** — stronger reasoning & JSON consistency, still comfortably fits 6 GB VRAM (~1.6–2x slower). |
| `llama3.2:3b` | 3.2B | `Q4_K_M` | ~2.0 GB | ~3.0 GB | 128k | **Yes** | No | No | Viable cross-family comparison candidate; requires adversarial prompt-injection re-testing. |
| `qwen2.5-coder:3b` | 3.0B | `Q4_K_M` | ~1.9 GB | ~2.9 GB | 32k | **Yes** | No | No | Optional specialist for PowerShell/SQLi/XML/JSON script analysis. |
| `qwen2.5:7b` | 7.6B | `Q4_K_M` | ~4.7 GB | ~5.9 GB | 32k | **Tight / Offload** | No | No | **Not recommended as default** on 6 GB laptop GPU; KV cache overflows to system RAM, causing ~15–40s+ latency. Prefer ≥12 GB GPU or Colab. |

## Practical Recommendation

1. Keep **`qwen2.5:1.5b` + hybrid RAG + optimized `prompt_v2`** as the zero-download default baseline.
2. If higher multi-hop reasoning accuracy is desired later, benchmark **`qwen2.5:3b`** (`ollama pull qwen2.5:3b`, ~1.9 GB) against the exact same `training/dataset/ai_eval_v1.jsonl` test split via `scripts/run_phase7_benchmark.py`.
3. Do **not** assume larger models automatically outperform RAG-grounded smaller models on schema-constrained SOC tasks without running the benchmark.
