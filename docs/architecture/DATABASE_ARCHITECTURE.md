# SAFE_WITH_ME — Database Architecture

**Primary Engine:** PostgreSQL 16 Alpine (`psycopg 3.3.10`, SQLAlchemy 2.0)  
**Migrations:** Alembic `0001_phase1_foundation` → `0008_phase10_incidents_response` (**22 tables**, 10 FKs, 132 indexes verified live in Phase 11)  
**Unit Test Engine:** In-memory SQLite (`sqlite:///:memory:`) via FastAPI dependency overrides

## 1. Migration Chain

| Revision | Tables Added |
| --- | --- |
| `0001_phase1_foundation` | `integrations`, `audit_logs` |
| `0002_phase2_telemetry` | `agents`, `security_events` |
| `0003_phase3_detection` | `detection_rules`, `mitre_techniques`, `threat_indicators`, `alerts`, `correlated_incidents` |
| `0004_phase4_ai_conversations` | `ai_conversations`, `ai_messages` |
| `0005_phase5_rag` | `knowledge_documents`, `knowledge_chunks` |
| `0006_phase6_datasets` | `datasets`, `dataset_records`, `dataset_evaluations` |
| `0007_phase8_auth_rbac` | `users`, `user_sessions` *(plus supporting auth columns/indexes)* |
| `0008_phase10_incidents_response` | `incident_cases`, `incident_activities`, `response_actions` |

*(Total 22 tables including `alembic_version` verified against live PostgreSQL.)*

## 2. Incident Management Lifecycle (Diagram 9)

```mermaid
stateDiagram-v2
    [*] --> New: Manual Create or Promote Correlated Incident
    New --> Open: Analyst Triage
    Open --> Investigating: Assign Owner / Add Notes & Evidence
    Investigating --> Contained: Human-Approved SIMULATED Action
    Contained --> Resolved: Resolution Notes Recorded
    Resolved --> Closed: Final Sign-Off
    Closed --> Investigating: Reopen with Audit Entry
    Resolved --> Investigating: Reopen with Audit Entry
```

Every transition, note, evidence item, AI summary, and `SIMULATED` response approval/rejection writes an immutable entry to `incident_activities` and `audit_logs`.
