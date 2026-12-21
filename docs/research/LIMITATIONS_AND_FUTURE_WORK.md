# SAFE_WITH_ME — Limitations & Future Work

## Honest Technical Limitations (Release v0.1.0)

1. **No Fine-Tuned Qwen Adapter Yet:** LoRA/QLoRA training is deferred until a larger, licensed, human-verified training split (≥500–1,000 examples vs current `train=2`) is built.
2. **`qwen2.5:3b` Comparison Pending:** Earlier `ollama pull qwen2.5:3b` stopped due to DNS interruption; hardware (`RTX 3050 6 GB` / `32 GB RAM`) can evaluate it later.
3. **Authenticated Browser E2E Pending Rotation:** Public/unauth/invalid/RBAC Playwright tests pass (`4 passed, 3 skipped`); 3 authenticated tests and 7 authenticated screenshots await interactive password rotation of `p13_admin`.
4. **Upstream Dependency Advisories:** `chromadb 1.5.9` (4 remote-server advisories; unused embedded local mode) and transitive `orjson 3.13.0` (4 advisories) currently have **no upstream patched releases** on PyPI.
5. **Localhost-Only Auth Storage:** `sessionStorage` Bearer tokens are retained for localhost HTTP; LAN/WAN hosting requires TLS 1.2+/1.3, strict CSP, and `HttpOnly; Secure; SameSite=Strict` cookies + CSRF protection.
6. **Single-Node Rate Limiter:** In-memory sliding-window throttling is suitable for single-node deployments only.
7. **Remote CI Not Executed:** `.github/workflows/ci.yml` passed strict YAML and local checks but has not been pushed to GitHub Actions.

## Recommended Future Work

- Curate ≥500 licensed, human-reviewed cybersecurity investigation examples and run a controlled Model A (`qwen2.5:1.5b` + RAG) vs Model B (`qwen2.5:1.5b` + LoRA + RAG) experiment.
- Benchmark `qwen2.5:3b` or compact Qwen3 models locally once network connectivity is stable.
- Re-run `pip-audit` and upgrade `chromadb` / `orjson` as soon as upstream fixes ship.
- Add TLS reverse proxy, `Content-Security-Policy`, and `HttpOnly` cookie + CSRF auth for multi-user remote hosting.
- Add live Wazuh/Suricata sensor feeds in an isolated lab VLAN.
