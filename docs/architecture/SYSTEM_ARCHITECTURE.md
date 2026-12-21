# SAFE_WITH_ME — System Architecture (Final Release v0.1.0)

**Official Project Name:** `SAFE_WITH_ME`  
**Status:** Phases 0–16 Implemented (Final Planned Release Candidate)  
**Deployment Model:** Localhost-first 3-container Docker Compose (`127.0.0.1` bindings only)

> Historical Phase 1 architecture notes remain preserved in [docs/SYSTEM_ARCHITECTURE.md](../SYSTEM_ARCHITECTURE.md). This document reflects the actual Phase 16 implementation.

---

## 1. Overall System Architecture (Diagram 1)

```mermaid
flowchart TB
    subgraph Client["Analyst Browser (127.0.0.1:3000)"]
        UI["React 18 + TypeScript + Vite + Tailwind SOC UI"]
        CTX["AuthContext + sessionStorage Bearer Token"]
        UI --> CTX
    end

    subgraph Edge["Frontend Container (Nginx 1.27 Alpine)"]
        NGX["Static SPA + Security Headers"]
    end

    subgraph Backend["Backend Container (FastAPI, Python 3.11, non-root)"]
        MW["RequestLoggingMiddleware + SecurityHeadersMiddleware + CORSMiddleware"]
        AUTH["Auth & 4-Role / 22-Perm RBAC"]
        ING["Telemetry Parsers & Deduplication"]
        DET["Detection Rules, Union-Find Correlation & EGAP Risk"]
        OPS["Incident Cases, Timeline & SIMULATED Response"]
        AI["AIService (Compact v2 Prompt + Citation/MITRE Auditor)"]
        RAG["RAGService (Hybrid alpha=0.50 + Reranker)"]
        DS["Dataset Registry, Stratified Split & Eval"]
        EVAL["AI Benchmark & Security v3 Suite"]
        MW --> AUTH --> ING & DET & OPS & AI & RAG & DS & EVAL
    end

    subgraph Storage["Persistent Local Storage (Docker Volumes)"]
        PG[("PostgreSQL 16 (22 Tables, Alembic 0008)")]
        CHROMA[("ChromaDB 1.5.9 (safe_with_me_kb)")]
        ONNX[("ONNX Cache (all-MiniLM-L6-v2, 384-dim CPU)")]
        DVOL[("Datasets & Uploads Volumes")]
    end

    subgraph HostAI["Host Local AI Runtime"]
        OLLAMA["Ollama (host.docker.internal:11434) · qwen2.5:1.5b"]
    end

    UI -->|HTTP GET| NGX
    CTX -->|REST JSON /api/v1/*| MW
    ING & DET & OPS & AUTH & DS --> PG
    AI --> PG
    AI --> RAG
    AI -. HTTP Inference .-> OLLAMA
    RAG --> CHROMA
    RAG --> ONNX
    DS & RAG --> DVOL
```

---

## 2. Frontend / Backend Communication (Diagram 2)

```mermaid
sequenceDiagram
    actor Analyst
    participant UI as React SPA (Overview / SOC Pages)
    participant API as apiFetch() (services/api.ts)
    participant BE as FastAPI (/api/v1/*)
    participant DB as PostgreSQL 16

    Analyst->>UI: Open module or submit action
    UI->>API: Call typed endpoint helper
    API->>BE: Request + Authorization: Bearer <token> + X-Request-ID
    BE->>BE: SecurityHeaders + CORS + RequestLogging
    alt Protected endpoint
        BE->>DB: Lookup SHA-256(token) in user_sessions
        alt Missing / expired / revoked
            BE-->>API: 401 Unauthorized
            API->>UI: Clear sessionStorage & dispatch safe-with-me:unauthorized
        else Insufficient RBAC permission
            BE->>DB: Insert audit_logs (authz.denied)
            BE-->>API: 403 Forbidden
        else Authorized
            BE->>DB: Execute query / write audit_logs
            BE-->>API: 200 JSON + X-Request-ID + Cache-Control: no-store
        end
    end
```

---

## 3. Docker Deployment Architecture (Diagram 10)

```mermaid
flowchart LR
    subgraph Host["Windows 11 Host (127.0.0.1)"]
        BR["Browser / Playwright (Edge)"]
        OL["Ollama Service (:11434) · qwen2.5:1.5b"]
        DOCS["./docs, ./training, ./knowledge-base (:ro)"]
    end

    subgraph Compose["Docker Compose Stack"]
        FE["safe_with_me_frontend (nginx:1.27-alpine) · 127.0.0.1:3000->80"]
        BE["safe_with_me_backend (python:3.11-slim, user: safewithme) · 127.0.0.1:8000->8000"]
        DB["safe_with_me_db (postgres:16-alpine) · 127.0.0.1:5432->5432"]
    end

    subgraph Vols["Named Persistent Volumes"]
        V1[("postgres_data")]
        V2[("chroma_data")]
        V3[("dataset_data")]
        V4[("uploads_data")]
        V5[("onnx_cache (~80M)")]
    end

    BR -->|HTTP :3000| FE
    BR -->|REST :8000| BE
    FE -. depends_on healthy .-> BE
    BE -. depends_on healthy .-> DB
    BE -->|host.docker.internal:11434| OL
    DOCS -->|read-only bind mounts| BE
    DB --- V1
    BE --- V2 & V3 & V4 & V5
```

---

## 4. Architecture Index

- [Backend Architecture](./BACKEND_ARCHITECTURE.md) — FastAPI structure, Telemetry Ingestion (Diagram 3), Detection & Correlation Pipeline (Diagram 4)
- [Frontend Architecture](./FRONTEND_ARCHITECTURE.md) — React/TypeScript SPA, lazy routing, `AuthContext`, page matrix
- [Database Architecture](./DATABASE_ARCHITECTURE.md) — PostgreSQL 16 schema (22 tables), Alembic `0001→0008`, Incident Lifecycle (Diagram 9)
- [AI Architecture](./AI_ARCHITECTURE.md) — Ollama `qwen2.5:1.5b`, `AIService` (Diagram 5), Dataset & Eval Pipeline (Diagram 7)
- [RAG Architecture](./RAG_ARCHITECTURE.md) — ChromaDB, ONNX CPU embeddings, Hybrid Retrieval Pipeline (Diagram 6)
- [Security Architecture](./SECURITY_ARCHITECTURE.md) — Authentication & RBAC Flow (Diagram 8), headers, guardrails, injection defenses
