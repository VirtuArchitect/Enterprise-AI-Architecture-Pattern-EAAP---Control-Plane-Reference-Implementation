# EAAP Control Plane

Enterprise AI Architecture Pattern (EAAP) - Control Plane Reference Implementation

**Framework references:** EAAP v1.0, EAAP-DEF-001 v1.0, EAAP-DEF-001-AMD-001 v1.3,  
EAAP-ARCH-001/002/003/003A/004/005/006, EAAP-CORE-001

---

## What This Is

The EAAP Control Plane is a production-grade governance and orchestration platform implementing the EAAP framework for deterministic enterprise AI. It is **not a chatbot**. It is:

- A governance enforcement system (GR-001 to GR-011)
- A deterministic orchestration engine (EAAP-ARCH-003)
- A domain-isolated agent framework (EAAP-ARCH-001)
- A Plan-Approve-Execute-Audit execution controller
- An immutable audit trail system (GR-008)
- An air-gapped deployment ready platform

---

## Architecture

6-layer EAAP architecture (EAAP-CORE-001):

```
Layer 1: Orchestration       → eaap-orchestrator (port 8000)
Layer 2: Governance          → eaap-governance (port 8001)
Layer 3: Domain Intelligence → domain agents (eaap-agents)
Layer 4: Knowledge/Evidence  → eaap-evidence-engine (Phase 2)
Layer 5: Execution           → eaap-execution-gateway (port 8002)
Layer 6: Audit/Traceability  → eaap-audit (port 8003)
```

---

## Quick Start

```bash
# 1. Install dependencies
make install

# 2. Run tests (no Docker required)
make test

# 3. Run the example workflow
make example

# 4. Start the full platform stack
cp .env.example .env
make up
```

Services available at:
- Orchestrator API: http://localhost:8000/docs
- Governance API:   http://localhost:8001/docs
- Gateway API:      http://localhost:8002/docs
- Audit API:        http://localhost:8003/docs
- Prometheus:       http://localhost:9090
- Grafana:          http://localhost:3001

---

## Governing Rules

All 11 EAAP governing rules (GR-001 to GR-011) are implemented and evaluated on every request:

| Rule | Description | Blocking |
|------|-------------|---------|
| GR-001 | Governance before action | Yes |
| GR-002 | Evidence must be classified (EC-1 to EC-5) | Yes |
| GR-003 | Confidence must be quantified | Yes |
| GR-004 | Human approval required above threshold | No (routes to workflow) |
| GR-005 | Conflicts resolved before execution | Yes |
| GR-006 | Conservative path when uncertainty exists | No (escalates) |
| GR-007 | Automation Gateway sole execution interface | Yes |
| GR-008 | Immutable audit trail required | Yes |
| GR-009 | Rollback plan required before execution | Yes |
| GR-010 | Domain isolation - no cross-domain contamination | No (warns) |
| GR-011 | Accountability domains named before deployment | No (warns) |

---

## Execution Safety Model

All infrastructure-modifying actions follow:

```
PLAN → APPROVE → EXECUTE → AUDIT

PLAN:    Orchestrator produces recommendation + rollback metadata
APPROVE: Human approval per tier (T0=automated, T1=1 approver, T2=2, T3=CAB)
EXECUTE: Automation Gateway validates token + executes via connector
AUDIT:   Cryptographically chained immutable event record (GR-008)
```

The AI layer **never** directly accesses infrastructure (GR-007).

---

## Repository Structure

```
eaap-control-plane/
├── shared/              Canonical models, enums, confidence engine, audit utilities
├── orchestrator/        EAAP-ARCH-003 decision pipeline (main service)
├── governance/          GR-001 to GR-011 rule evaluators (governance engine)
├── execution-gateway/   Automation Gateway - sole execution interface (GR-007)
├── agents/              Domain agent framework + Nutanix agent (EAAP-ARCH-001)
├── audit/               Immutable audit service (GR-008)
├── policy-engine/       Organisational policy enforcement (Phase 2)
├── evidence-engine/     RAG/vector knowledge retrieval (Phase 2)
├── api/                 OpenAPI contracts
├── docs/
│   ├── adr/             Architecture Decision Records (ADR-001 to ADR-004)
│   ├── hld/             High Level Design (EAAP-ARCH-005-HLD)
│   ├── threat-model/    EAAP-THREAT-MODEL-001 (9 threat categories)
│   └── runbooks/        Operational runbooks (Phase 2)
├── security/
│   └── rbac/            RBAC model (roles, permissions, tier requirements)
├── deployments/
│   ├── docker/          Dockerfiles + postgres init + prometheus config
│   └── kubernetes/      K8s manifests (Phase 3)
├── examples/
│   └── workflows/       Nutanix cluster expansion end-to-end workflow
└── tests/               Integration + E2E test suites (Phase 2)
```

---

## Phase Delivery

| Phase | Status | Key Deliverables |
|-------|--------|-----------------|
| 1 | **Complete** | Shared models, Governance Engine (GR-001–011), Orchestration Pipeline (EAAP-ARCH-003), Execution Gateway, Nutanix Domain Agent, Docker stack, ADRs, Tests (28 pass) |
| 2 | Planned | 12 domain agents, Policy Engine, Evidence Engine (RAG/Qdrant), PostgreSQL persistence, NATS async delegation |
| 3 | Planned | React UI, Grafana dashboards, Kubernetes manifests, Vault integration, mTLS |
| 4 | Planned | Plugin SDK, ITSM integration, Temporal workflows |

---

## Air-Gapped Deployment

The platform is designed for sovereign/air-gapped environments:

1. Replace `LLM_PROVIDER=anthropic` with `LLM_PROVIDER=ollama` + `OLLAMA_BASE_URL`
2. All images pulled once, then operated offline
3. No external dependencies at runtime
4. Vault operates in dev/sealed mode without internet
5. See `deployments/docker/` for air-gapped docker-compose configuration

---

## Framework Alignment

This implementation is aligned with:
- EAAP v1.0 (published preprint, May 2026)
- EAAP-DEF-001-AMD-001 v1.3 (AI Trust Boundary Model, GR-011)
- EAAP-ARCH-001 v1.0 (Domain Agent Model - 6 mandatory structural components)
- EAAP-ARCH-003 v1.0 (Orchestration Decision Model - 10-step flow)
- EAAP-OPS-001 v1.1 (AI Operational Risk Controls - audit and escalation)
