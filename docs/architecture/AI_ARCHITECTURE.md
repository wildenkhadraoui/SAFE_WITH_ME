# SAFE_WITH_ME — AI & Evaluation Architecture

**Local Runtime:** Ollama (`http://localhost:11434` / `host.docker.internal:11434`)  
**Active Model:** `qwen2.5:1.5b` (Q4_K_M quantization, unchanged pretrained weights)  
**Production Prompt:** Compact v2 rules inside `SOC_SYSTEM_PROMPT` (`temperature=0.2`, `num_ctx=4096`, `max_tokens=768`)  
**Autonomous Actions:** Hard-disabled (`human_review_required: true`)

## 1. AI Analyst Architecture (Diagram 5)

```mermaid
flowchart TB
    Q["Analyst Request (Chat / Event / Alert / Incident / Risk)"] --> CB["ContextBuilder (PostgreSQL Records)"]
    Q --> INJ["34-Pattern Prompt-Injection Signal Detector"]
    CB --> WRAP["Untrusted Data Delimiter Escaping"]
    INJ --> WRAP
    Q -. optional RAG .-> RAG["Hybrid RAG Retriever (Top-3, alpha=0.50, Rerank)"]
    RAG --> WRAP
    WRAP --> PROMPT["SOC_SYSTEM_PROMPT (Compact v2) + Evidence Context"]
    PROMPT --> OL["OllamaClient (qwen2.5:1.5b, timeout=90s)"]
    OL -->|Success| VAL["ResponseValidator (JSON Parse + Fallback Prose Parser)"]
    OL -. Unavailable / Timeout .-> FB["Graceful Deterministic Fallback"]
    VAL --> AUDIT["Server-Side MITRE Catalog + Retrieved Citation Audit"]
    AUDIT --> PERSIST[("PostgreSQL: ai_conversations, ai_messages, audit_logs")]
```

## 2. Dataset Engineering & Evaluation Pipeline (Diagram 7)

```mermaid
flowchart LR
    CAT["Curated HF Dataset Catalog (10 Entries, License/Provenance)"] --> IMP["Bounded Importer (CSV/JSON/JSONL/TXT)"]
    IMP --> PROF["Quality Profiler + Taxonomy Mapping + Dedup"]
    PROF --> SPLIT["Deterministic Stratified / Temporal Split (seed=42)"]
    SPLIT --> DETEVAL["Detection Rule Eval (APPLICABLE / NOT_APPLICABLE + Confusion Matrix)"]
    AISET["Versioned AI Eval Sets (ai_eval_v1.jsonl, ai_security_v3.jsonl)"] --> BENCH["Reproducible Runner (No LLM-as-Judge)"]
    BENCH --> HIST["Append-Only Results (docs/phase12_experiments/*.json)"]
    HIST --> LAB["AI Model Laboratory UI + CWE-1236 Safe JSON/CSV Export"]
```

### Fine-Tuning Status
No LoRA/QLoRA fine-tuning has been executed. Feasibility studies (Phases 7 & 12) honestly deferred training because only `train=2` isolated labeled examples were available (≥500–1,000 recommended).
