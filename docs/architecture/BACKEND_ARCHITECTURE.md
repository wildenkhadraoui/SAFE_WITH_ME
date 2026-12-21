# SAFE_WITH_ME — Backend Architecture

The backend is a modular FastAPI application (`backend/app/`) running on Python 3.11 with SQLAlchemy 2.0, Alembic migrations, Pydantic Settings, and structured JSON/text logging with `SensitiveDataFilter` redaction.

## 1. Layer Breakdown

| Directory | Responsibility |
| --- | --- |
| `backend/app/main.py` | App factory, lifespan production-readiness gate, CORS, security headers, logging middleware, safe 500 handler |
| `backend/app/core/` | `config.py` (typed `Settings`), `logging.py` (JSON/text formatter, `X-Request-ID`, secret scrubbing) |
| `backend/app/api/` | 14 versioned route modules under `/api/v1` (`health`, `system`, `auth`, `admin`, `agents`, `events`, `detection`, `intelligence`, `ai`, `ai_eval`, `rag`, `datasets`, `incidents`, `integrations`, `operations`) |
| `backend/app/security/` | `passwords.py` (`bcrypt` cost 12, SHA-256 tokens), `rbac.py` (4 roles / 22 perms), `deps.py` (fail-closed deps), `rate_limit.py` (sliding window), `middleware.py` |
| `backend/app/services/` | Telemetry parsers, detection engine, Union-Find correlator, EGAP risk scorer, local TI, AI service, RAG service, dataset engineering, incident ops |
| `backend/app/models/` | SQLAlchemy ORM models mapping to 22 PostgreSQL tables |

## 2. Telemetry Ingestion Pipeline (Diagram 3)

```mermaid
flowchart LR
    SRC1["Suricata EVE JSON / NDJSON"] --> PARSE["Source-Specific Parsers"]
    SRC2["Windows Sysmon / Security EVTX JSON"] --> PARSE
    SRC3["Linux auth.log / Syslog"] --> PARSE
    SRC4["Wazuh Alert JSON / Optional API"] --> PARSE
    PARSE --> NORM["Normalized Event Schema + Origin Tag (real | synthetic | lab_demo)"]
    NORM --> HASH["SHA-256 Deduplication Hash"]
    HASH --> DB[("PostgreSQL: security_events & agents")]
    DB --> EXP["Events Explorer API (/api/v1/events)"]
```

## 3. Detection & Alert Correlation Pipeline (Diagram 4)

```mermaid
flowchart LR
    EV[("security_events (origin-isolated)")] --> RULES["7 Configurable Detection Rules"]
    RULES --> DEDUP["Alert Deduplication & MITRE Catalog Mapping"]
    DEDUP --> TI["Local IOC Enrichment (+ Optional VT/AbuseIPDB/OTX)"]
    TI --> RISK["Explainable 0–100 EGAP Risk Score"]
    RISK --> AL[("alerts")]
    AL --> UF["Union-Find Correlator (host, user, IP, time window)"]
    UF --> INC[("correlated_incidents")]
    INC --> PROMO["Promote to Managed Incident Case"]
```

### Real vs. Synthetic Isolation
Events tagged `synthetic` or `lab_demo` are strictly isolated from `real` events during correlation so demonstration data can never contaminate operational incidents.
