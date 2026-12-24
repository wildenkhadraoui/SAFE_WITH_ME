# SAFE_WITH_ME — ScreenDub Voiceover Script (Ready to Paste)

Upload [SAFE_WITH_ME_Full_Demo_5min.webm](./SAFE_WITH_ME_Full_Demo_5min.webm) to **https://www.screendub.io** (or any video narrator/editor like CapCut, ElevenLabs, or Clipchamp), select a calm, clear professional voice, and paste the script below (aligned chapter-by-chapter with the video).

> **Note:** No passwords, API keys, or private credentials are included in this narration.

---

## Full Continuous Narration (Copy & Paste)

Welcome to SAFE_WITH_ME — an AI-powered, local-first defensive Security Operations Center platform built with React, TypeScript, FastAPI, PostgreSQL, Docker Compose, Wazuh, ChromaDB, and Ollama running Qwen 2.5 locally.

We start on the unauthenticated overview screen. Notice the platform never fabricates live data and enforces zero-trust access by default. When we click Check Dependencies, SAFE_WITH_ME probes all eight core services in real time — API, PostgreSQL, Ollama, the Qwen 2.5 1.5B model, ChromaDB vector storage, CPU ONNX embeddings, and local dataset and upload storage — and every single one reports healthy.

Next, we sign in through the Administration login gate. Passwords are protected with bcrypt cost 12, sessions are stored strictly as SHA-256 digests, and login attempts are protected by per-IP rate limiting and automatic account lockout.

Now inside the Neon Cyber Shield SIEM Overview, we see live severity counts — Critical, High, Medium, and Low alerts — along with our active alerts table, alerts over time, severity distribution donut, top offenses, recent incidents, and telemetry log timeline. Every demonstration record is explicitly tagged as synthetic, ensuring lab data never contaminates real operational telemetry.

Moving into Events Explorer, SAFE_WITH_ME normalizes telemetry from Suricata EVE JSON, Windows Sysmon and Security logs, Linux auth.log and syslog, and Wazuh SIEM alerts, with SHA-256 deduplication to prevent duplicates. Let's filter specifically to Wazuh and open the raw event drawer to confirm that the original JSON payload is preserved intact for forensic investigation.

In Detection Rules, seven configurable rules cover SSH brute force, suspicious encoded PowerShell, network reconnaissance, file-integrity monitoring, and sudo privilege escalation — each mapped directly to MITRE ATT&CK techniques.

In Alerts, deduplicated detections are ranked by explainable risk score so analysts immediately triage the most critical threats first. Clicking an alert reveals its rule explanation, supporting evidence, MITRE mapping, and score breakdown.

Next, the Correlation module uses a Union-Find clustering algorithm to group related alerts sharing hosts, users, or IP addresses within a configurable time window — explaining exactly why alerts were grouped while keeping real and synthetic telemetry strictly isolated.

In Risk Analysis, SAFE_WITH_ME implements a transparent zero-to-one-hundred EGAP risk formula combining severity, confidence, threat intelligence, asset criticality, and correlated frequency. Running the interactive simulator shows every factor's exact contribution instead of hiding behind a black box.

Now let's explore Threat Intelligence. All three external providers — VirusTotal, AbuseIPDB, and AlienVault OTX — are configured securely on the server side in standby mode, meaning no sensitive logs leave this machine automatically without an explicit outbound lookup. Analysts can also store and search local indicators of compromise offline. Here we add and query a synthetic indicator matching one of our active alerts.

In MITRE ATT&CK, a verified local technique catalog connects detection rules and alerts to real technique IDs — and doubles as a server-side guardrail that flags any fabricated MITRE IDs an AI model might invent.

Moving to Incidents, analysts manage the complete case lifecycle — from new and open, through investigating, contained, resolved, and closed — with chronological timelines, notes, evidence, and strict safety controls. Autonomous execution is hard-disabled: every containment action requires explicit human approval and runs strictly in simulation mode.

Next is the Knowledge Base powering local Retrieval-Augmented Generation. Seven defensive playbooks and references are indexed into forty-nine vectors inside embedded ChromaDB using CPU-based ONNX all-MiniLM-L6-v2 embeddings — leaving all GPU VRAM free for the language model. Running a hybrid vector-plus-keyword search returns ranked, cited playbook passages in milliseconds.

Now let's test the AI Security Analyst live. We type a real defensive question asking what steps a SOC analyst should take after detecting SSH brute-force attempts and suspicious encoded PowerShell. Ollama executes Qwen 2.5 1.5B completely locally — zero cloud API keys, zero data leaving the machine. When the grounded answer arrives, SAFE_WITH_ME strictly separates Observed Evidence from PostgreSQL, Retrieved Knowledge citations from ChromaDB, AI Interpretation, Uncertainty, and Human-Reviewed Next Steps.

In Dataset Intelligence, a curated catalog of ten Hugging Face cybersecurity datasets tracks licensing, verification status, provenance, and leakage-free evaluation splits for detection rules.

In AI Model Laboratory, reproducible benchmarks show measurable gains: hybrid RAG and compact prompting reduced hallucination rate from ten percent down to zero percent, raised evidence grounding from seventy to eighty-five percent, and achieved twenty-six out of twenty-six recall with zero benign false positives on the thirty-case Security v3 prompt-injection suite. Fine-tuning was honestly deferred because only two isolated labeled training examples exist — far below the five hundred to one thousand required for a valid LoRA experiment.

Now look at Integrations — live verified health across the entire stack. Wazuh SIEM is connected live to our running Wazuh Manager API version 4.14.7 with all three agents online. Suricata, Windows Sysmon, Linux auth.log, Ollama, ChromaDB, and our local IOC database are all ready and active, and VirusTotal, AbuseIPDB, and AlienVault OTX are configured in standby — with zero secrets exposed anywhere.

In Settings, we confirm all twenty-two granted administrator permissions, Autonomous Response disabled, Simulation Mode active, and sanitized JSON and CSV operational exports.

Finally, in Administration, we see user lifecycle management, active session revocation, and immutable audit logs capturing every login, query, and analyst action with zero leaked credentials.

That is SAFE_WITH_ME — a secure, reproducible, local-first AI-powered defensive SOC platform. Explore the full source code, architecture diagrams, screenshots, and technical PDF report on GitHub. Thank you for watching!

---

## Chapter-by-Chapter Quick Cues

| Chapter | Screen | Voiceover Focus |
| --- | --- | --- |
| `01 / 16` | Overview (logged out) | Local-first mission, 8/8 live dependency probe |
| `02 / 16` | Administration Login | `bcrypt(12)`, SHA-256 sessions, rate limit & lockout |
| `03 / 16` | SIEM Dashboard | Severity KPIs, Active Alerts, charts, `SYNTHETIC` badges |
| `04 / 16` | Events Explorer (Wazuh) | 4 parsers, SHA-256 dedup, raw Wazuh JSON drawer |
| `05 / 16` | Detection Rules | 7 configurable rules mapped to MITRE ATT&CK |
| `06 / 16` | Alerts | Deduplicated alerts, risk ranking, bulk triage |
| `07 / 16` | Correlation | Union-Find clustering, real/synthetic isolation |
| `08 / 16` | Risk Analysis | Transparent 0–100 EGAP formula + live simulator |
| `09 / 16` | Threat Intelligence | VT, AbuseIPDB, OTX standby + local synthetic IOC |
| `10 / 16` | MITRE ATT&CK | Verified catalog auditing AI output |
| `11 / 16` | Incidents | Case lifecycle, timeline, strictly `SIMULATED` response |
| `12 / 16` | Knowledge Base (RAG) | ChromaDB (49 vectors) + CPU ONNX hybrid search |
| `13 / 16` | AI Security Analyst | Live `qwen2.5:1.5b` query + grounded separated output |
| `14 / 16` | Dataset Intelligence | 10 curated HF datasets, provenance & splits |
| `15 / 16` | AI Model Laboratory | `10%→0%` hallucinations, `26/26` Security v3, honest deferral |
| `16 / 16` | Integrations / Settings / Admin | **Live Wazuh v4.14.7 `CONNECTED`**, guardrails & audit logs |
