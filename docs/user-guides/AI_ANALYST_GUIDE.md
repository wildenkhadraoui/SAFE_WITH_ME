# SAFE_WITH_ME — AI Analyst Guide

1. **Local-Only Execution:** Runs `qwen2.5:1.5b` locally through Ollama. No cloud API key is required; telemetry never leaves your machine.
2. **Evidence First:** Responses separate Observed Evidence (database), Retrieved Knowledge (RAG citations), AI Interpretation, Uncertainty, and Human-Reviewed Next Steps.
3. **Injection Defenses:** Embedded instructions inside logs or uploaded docs are wrapped in untrusted delimiters and checked by a 34-pattern prompt-injection detector; emitted MITRE IDs are checked against the local verified catalog.
4. **Graceful Degradation:** If Ollama is unavailable or times out, the API returns a deterministic fallback clearly flagged as `fallback_used: true`.
5. **AI Model Laboratory:** Review append-only benchmark comparisons, RAG IR metrics, the 30-case Security v3 scorecard, and export sanitized JSON/CSV reports.
