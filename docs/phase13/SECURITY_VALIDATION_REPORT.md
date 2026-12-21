# SAFE_WITH_ME — Phase 13 Security Validation Report

**Date:** 2026-12-21  
**Scope:** Live running Docker Compose stack (`127.0.0.1:5432`, `127.0.0.1:8000`, `127.0.0.1:3000`)

| Control | Status | Live Evidence |
| --- | --- | --- |
| Bootstrap Admin & Approval Gate | **PASS** | `p13_admin` bootstrapped via `/auth/register`; `3` subsequent users blocked from login until approved (`auth.login_blocked=3`) |
| 4-Role RBAC & Audit Trail | **PASS** | `admin`, `security_engineer`, `soc_analyst`, `viewer` persisted; `authz.denied=4`; `52` audit rows across `18` actions |
| Deactivation & Session Revocation | **PASS** | `p13_viewer` persisted with `is_active=f` via `admin.user_update` |
| Unauthenticated `401` Enforcement | **PASS** | `6/6` protected routes (`/events`, `/alerts`, `/incidents`, `/operations/integrations`, `/ai/evaluation/experiments`, `/admin/users`) returned `401` |
| Security Headers & Request ID | **PASS** | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, `X-Request-ID` present |
| CORS Restrictions | **PASS** | `http://localhost:3000` allowed; `https://evil.example.invalid` rejected (`null`, HTTP `400`) |
| Secret Redaction in Settings API | **PASS** | `login_rate_limit="admin_only"` for `soc_analyst`; zero `secret_key` in response |
| Localhost-Only Docker Ports | **PASS** | All 3 containers bound strictly to `127.0.0.1` |
| Non-Executing Response Simulation | **PASS** | `autonomous_response_enabled=false`, `response_simulation_mode=true`, DB row `is_simulated=t`, `execution_mode=SIMULATED` |
| Nginx Hardening | **PASS** | `Server: nginx` (version hidden), `X-Frame-Options: DENY` |
| Deleted RAG Doc Isolation | **PASS** | `found_after_delete=false` on live hybrid+rerank query |
| Prompt Injection & MITRE Defense | **PASS** | Security v3 `TP/FP/TN/FN=26/0/4/0` (Phase 12.1); does **not** guarantee immunity to paraphrased/obfuscated attacks |
