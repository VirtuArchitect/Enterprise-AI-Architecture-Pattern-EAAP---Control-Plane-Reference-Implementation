# Architecture Overview

Tags: #eaap #architecture

## Six-Layer Architecture

```mermaid
flowchart TB
    UI["React UI"]
    ORCH["Layer 1: Orchestrator\nport 8000"]
    GOV["Layer 2: Governance Engine\nport 8001"]
    AGENTS["Layer 3: Domain Agents\nport 8010"]
    EVID["Layer 4: Evidence Engine + Qdrant\nports 8006 / 6333"]
    GATE["Layer 5: Execution Gateway\nport 8002"]
    AUDIT["Layer 6: Audit Service\nport 8003"]
    APPROVAL["Approval Workflow\nport 8004"]
    POLICY["Policy Engine\nport 8005"]
    DB["PostgreSQL\nport 5432"]
    NATS["NATS JetStream\nports 4222 / 8222"]
    ITSM["ServiceNow / Jira"]

    UI --> ORCH
    ORCH --> AGENTS
    ORCH --> EVID
    ORCH --> GOV
    ORCH --> POLICY
    ORCH --> APPROVAL
    ORCH --> AUDIT
    ORCH --> DB
    ORCH --> ITSM
    ORCH --> NATS
    AGENTS --> NATS
    APPROVAL --> DB
    AUDIT --> DB
    EVID --> QDRANT["Qdrant"]
    GATE --> DB
```

## Orchestration Flow

```mermaid
sequenceDiagram
    participant User
    participant UI
    participant Orchestrator
    participant Agents
    participant Evidence
    participant Governance
    participant Policy
    participant Approval
    participant Audit
    participant ITSM

    User->>UI: Submit governed automation intent
    UI->>Orchestrator: POST /v1/orchestrate/
    Orchestrator->>Audit: REQUEST_RECEIVED
    Orchestrator->>Agents: Delegate to relevant domains
    Agents-->>Orchestrator: DomainRecommendation list
    Orchestrator->>Evidence: Retrieve grounding evidence
    Evidence-->>Orchestrator: EvidenceBundle
    Orchestrator->>Governance: Evaluate GR-001 to GR-011
    Orchestrator->>Policy: Evaluate organisation policy
    Orchestrator->>Approval: Persist approval request when T1+
    Orchestrator->>Audit: Chain orchestration events
    Orchestrator->>ITSM: Optional change request write-back
    Orchestrator-->>UI: Governed answer
```

## Key Design Decisions

- Synchronous HTTP remains the authority path for deterministic request/response behavior.
- NATS is used for durable event fan-out and observability.
- PostgreSQL is the state authority for requests, responses, approvals, tokens, rollback plans, and audit records.
- Qdrant is the evidence retrieval store.
- The UI is an operator console, not a marketing site.

See also:

- [[04 - Service Catalogue]]
- [[07 - Integrations]]
- [[09 - Validation Record]]

