# SAFE_WITH_ME — Portfolio Presentation Package

*All claims below reflect verified implementations and measured benchmarks from Phases 0–16. No commercial employment, fake users, or unverified production deployments are claimed.*

---

## 1. Concise Technical Project Description

**Problem:** Small security teams and learners face fragmented SIEM/IDS tools, alert fatigue, black-box AI chatbots that hallucinate indicators, and privacy risks from sending sensitive telemetry to cloud LLM APIs.

**Solution:** **SAFE_WITH_ME** is a local-first, full-stack defensive Security Operations Center (SOC) platform that unifies multi-source telemetry ingestion, deterministic detection/correlation, explainable risk scoring, MITRE ATT&CK mapping, incident case management, and **evidence-grounded local AI investigation** powered by `qwen2.5:1.5b` (Ollama) and hybrid RAG (`ChromaDB` + CPU ONNX `all-MiniLM-L6-v2`).

**Key Achievements:**
- End-to-end 3-container Docker Compose stack (`React 18/TypeScript/Vite/Nginx`, `FastAPI/SQLAlchemy/Alembic`, `PostgreSQL 16`, 22 tables, localhost-only bindings).
- Zero-paid-API defensive monitoring: Suricata EVE, Windows Sysmon/Security, Linux `auth.log`/syslog, Wazuh alerts, SHA-256 deduplication, 7 configurable rules, Union-Find correlator, and transparent 0–100 EGAP risk scoring.
- Reproducible RAG & AI evaluation: reduced measured hallucination rate from **`10% → 0%`**, raised evidence grounding **`70% → 85%`**, raised hybrid citations **`0% → 80%`**, achieved `HitRate@5=1.00` / `MRR=0.90` at **`28.1 ms`** retrieval latency, and passed 30-case Security v3 prompt-injection suite (`TP/FP/TN/FN=26/0/4/0`).
- Security-first engineering: `bcrypt` (cost=12), SHA-256 opaque sessions, 4-role / 22-permission RBAC, rate limiting/lockout, audit logging, CWE-1236 CSV protection, strictly `SIMULATED` human-approved response actions, and interactive password rotation.
- Automated verification: **67** backend Pytest tests, **11** frontend Vitest tests, clean Ruff & TypeScript, `0` npm prod vulnerabilities, SHA-256 backup/restore drills, GitHub Actions CI workflow (YAML validated), and Playwright E2E suite (system Edge).

---

## 2. CV Entry (Copy-Paste Ready)

**SAFE_WITH_ME — AI-Powered Defensive SOC & Threat Intelligence Platform** *(Independent Engineering Project, 2026)*  
*Python, FastAPI, PostgreSQL, SQLAlchemy, Alembic, React, TypeScript, Tailwind CSS, Docker Compose, Ollama (`qwen2.5:1.5b`), ChromaDB, ONNX, Pytest, Vitest, Playwright, GitHub Actions*

- Architected a 3-container localhost-first SOC platform ingesting Suricata EVE, Windows Sysmon/Security, Linux `auth.log`/syslog, and Wazuh alerts with SHA-256 deduplication, 7 rule-based detections, Union-Find correlation, verified MITRE ATT&CK mapping, and explainable 0–100 risk scoring (22 PostgreSQL tables).
- Engineered a local, zero-cloud-API AI analyst with Ollama (`qwen2.5:1.5b`) and hybrid RAG (ChromaDB + CPU ONNX `all-MiniLM-L6-v2`, `28.1 ms` retrieval, `MRR=0.90`), cutting measured hallucinations from `10%→0%` and raising evidence grounding from `70%→85%` on deterministic eval sets.
- Hardened platform security with `bcrypt` auth, SHA-256 opaque sessions, 4-role/22-permission RBAC, rate limiting/lockout, immutable audit logging, CWE-1236 CSV sanitization, 34-pattern prompt-injection detection (`100%` recall / `0%` FP on 30-case suite), and human-approved simulation-only incident response.
- Delivered release engineering & QA: 67 Pytest + 11 Vitest tests, Playwright E2E suite (system Edge), `pip-audit` & `npm audit` scans, PowerShell Docker lifecycle & backup/restore scripts with SHA-256 verification, and CI workflow.

---

## 3. LinkedIn Post Draft

> **Building SAFE_WITH_ME — A Local-First AI-Powered Defensive SOC Platform**
>
> Over the past several months I designed and built **SAFE_WITH_ME**, a defensive Security Operations Center platform engineered from first principles to answer a practical question: *how can we bring local LLMs and RAG into SOC triage without sacrificing privacy, explainability, or safety?*
>
> **What it does:**
> - Ingests & normalizes Suricata EVE, Windows Sysmon/Security, Linux `auth.log`, and Wazuh telemetry (strictly separating synthetic from real data)
> - Runs 7 configurable detection rules, Union-Find correlation, verified MITRE ATT&CK mapping, and explainable 0–100 EGAP risk scoring
> - Integrates local `qwen2.5:1.5b` (Ollama) + hybrid RAG (ChromaDB + CPU ONNX `all-MiniLM-L6-v2`) with server-side citation & MITRE validation
> - Enforces 4-role RBAC (`bcrypt`, SHA-256 sessions), audit logging, and strictly **simulation-only** human-approved response actions
>
> **Measured highlights:**
> - Hallucination rate: `10% → 0%` · Evidence grounding: `70% → 85%` · Citations: `0% → 80%`
> - Hybrid RAG: `HitRate@5 = 1.00`, `MRR = 0.90`, `28.1 ms` retrieval latency (CPU only)
> - Adversarial Security v3 (30 cases): `26/26` caught, `0` false positives
> - Engineering: 67 Pytest tests, 11 Vitest tests, Playwright E2E, Docker Compose, SHA-256 backup/restore drills
>
> **Honest lessons learned:** Fine-tuning (LoRA/QLoRA) was intentionally *deferred* because our isolated labeled split (`train=2`) wasn't large enough to justify claiming improvement over optimized RAG + compact prompting. Good security & ML engineering means publishing real limits alongside real results.
>
> `#Cybersecurity #SOC #SIEM #AI #RAG #FastAPI #React #TypeScript #Docker #DevSecOps #MITREATTACK #BlueTeam`

---

## 4. 5–8 Minute Live Demonstration Script (Safe Synthetic Data Only)

| Time | Segment | Screen / Action | Key Narration Point |
| --- | --- | --- | --- |
| `0:00–0:45` | Intro & Overview | **Overview** (`dashboard.png`) | Explain local-first mission, `8/8 HEALTHY` live dependencies, `Autonomous Response: Disabled`, `Simulation Only`, honest `0 real · 15 synthetic` telemetry badge. |
| `0:45–1:30` | Telemetry Ingestion | **Events Explorer** | Show normalized Suricata/Sysmon/Linux/Wazuh rows, `SYNTHETIC` tags, SHA-256 dedup, and raw payload drawer. |
| `1:30–2:30` | Detection & Correlation | **Detection Rules → Alerts → Correlation → Risk Analysis** | Show 7 rules, deduplicated alerts, Union-Find grouping, explainable 0–100 EGAP breakdown, and verified MITRE techniques. |
| `2:30–3:45` | Incident Lifecycle | **Incidents** | Open a correlated/managed case, inspect chronological timeline (system vs human actions), notes, and evidence. |
| `3:45–5:15` | AI Analyst & RAG | **AI Security Analyst & Knowledge Base** | Run alert analysis via local `qwen2.5:1.5b` + hybrid RAG (`alpha=0.50`). Highlight **Observed Evidence** vs **AI Interpretation**, **Uncertainty**, and verified citations. |
| `5:15–6:15` | Model Lab & Research | **AI Model Laboratory** | Walk through RAG ablation (`10%→0%` hallucination), Security v3 scorecard (`26/0/4/0`), and explain why fine-tuning was honestly deferred. |
| `6:15–7:00` | Simulated Response | **Incidents → Response Simulation** | Propose a `SIMULATED` action (e.g., `block_ip`), approve as analyst, confirm zero real OS/network execution and full audit trail. |
| `7:00–7:45` | Security & Admin | **Administration, Integrations & Settings** | Show 4-role RBAC, active sessions, immutable `audit_logs`, password rotation workflow, and zero exposed secrets. |
