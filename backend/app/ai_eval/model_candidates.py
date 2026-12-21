"""Hardware-grounded Ollama local model comparison matrix for RTX 3050 6GB + 32GB RAM."""

from __future__ import annotations

from typing import Any

# Honest assessment based on documented model specs and local hardware snapshot
# (NVIDIA GeForce RTX 3050 6GB Laptop GPU, 6144 MiB VRAM, 31.71 GiB RAM).
# Only qwen2.5:1.5b is currently downloaded and benchmarked live; others are NOT downloaded
# to avoid unnecessary bandwidth/storage consumption without user approval.
OLLAMA_MODEL_CANDIDATES: list[dict[str, Any]] = [
    {
        "model_tag": "qwen2.5:1.5b",
        "family": "Qwen2.5",
        "parameters": "1.5B",
        "quantization": "Q4_K_M",
        "disk_size_gb": 0.99,
        "est_vram_gb_4k_ctx": 1.6,
        "context_length_max": 32768,
        "fits_6gb_vram": True,
        "installed_locally": True,
        "benchmarked_live": True,
        "strengths": "Ultra-fast local inference (~4–11s CPU/GPU hybrid), reliable JSON mode, very low VRAM footprint leaving headroom for future tasks.",
        "limitations": "Limited nuance on complex multi-hop reasoning; sometimes paraphrases exact technical terms or omits secondary MITRE IDs without strong RAG/prompting.",
        "recommendation": "Active primary baseline model.",
    },
    {
        "model_tag": "qwen2.5:3b",
        "family": "Qwen2.5",
        "parameters": "3.0B",
        "quantization": "Q4_K_M",
        "disk_size_gb": 1.9,
        "est_vram_gb_4k_ctx": 2.9,
        "context_length_max": 32768,
        "fits_6gb_vram": True,
        "installed_locally": False,
        "benchmarked_live": False,
        "strengths": "Stronger instruction following, JSON consistency, and cybersecurity reasoning than 1.5B while still fitting comfortably in 6 GB VRAM.",
        "limitations": "~1.6–2x slower generation latency and double disk footprint vs 1.5B.",
        "recommendation": "Best next A/B upgrade candidate to benchmark (not yet downloaded).",
    },
    {
        "model_tag": "llama3.2:3b",
        "family": "Llama 3.2",
        "parameters": "3.2B",
        "quantization": "Q4_K_M",
        "disk_size_gb": 2.0,
        "est_vram_gb_4k_ctx": 3.0,
        "context_length_max": 131072,
        "fits_6gb_vram": True,
        "installed_locally": False,
        "benchmarked_live": False,
        "strengths": "Strong general English summarization and structured response adherence with long context support.",
        "limitations": "Not cybersecurity-specialized; requires prompt-injection testing before SOC use.",
        "recommendation": "Viable cross-family comparison candidate (not yet downloaded).",
    },
    {
        "model_tag": "qwen2.5-coder:3b",
        "family": "Qwen2.5-Coder",
        "parameters": "3.0B",
        "quantization": "Q4_K_M",
        "disk_size_gb": 1.9,
        "est_vram_gb_4k_ctx": 2.9,
        "context_length_max": 32768,
        "fits_6gb_vram": True,
        "installed_locally": False,
        "benchmarked_live": False,
        "strengths": "Stronger script/log syntax parsing (PowerShell, SQLi, bash, JSON/XML).",
        "limitations": "Less tuned for analyst prose/uncertainty calibration than general instruct variants.",
        "recommendation": "Optional specialist candidate for PowerShell/script triage (not yet downloaded).",
    },
    {
        "model_tag": "qwen2.5:7b",
        "family": "Qwen2.5",
        "parameters": "7.6B",
        "quantization": "Q4_K_M",
        "disk_size_gb": 4.7,
        "est_vram_gb_4k_ctx": 5.9,
        "context_length_max": 32768,
        "fits_6gb_vram": False,
        "installed_locally": False,
        "benchmarked_live": False,
        "strengths": "Substantially stronger reasoning and lower hallucination rate on nuanced SOC correlation.",
        "limitations": "Borderline/overflows 6 GB laptop VRAM with KV cache; forces partial CPU RAM offload (~15–40s+ latency).",
        "recommendation": "Not recommended as default on RTX 3050 6 GB laptop GPU; suitable for optional Colab/cloud or desktop ≥12 GB VRAM.",
    },
]
