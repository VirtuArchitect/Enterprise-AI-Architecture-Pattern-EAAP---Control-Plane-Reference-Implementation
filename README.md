# EAAP Control Plane

Enterprise AI Architecture Pattern (EAAP) - Control Plane Reference Implementation

**Framework references:** EAAP v1.0, EAAP-DEF-001 v1.0, EAAP-DEF-001-AMD-001 v1.3,  
EAAP-ARCH-001/002/003/003A/004/005/006, EAAP-CORE-001

---

## What This Is

The EAAP Control Plane is a production-oriented reference implementation of a governance and orchestration platform for deterministic enterprise AI. It is **not a chatbot**. It is:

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
Layer 4: Knowledge/Evidence  → eaap-evidence-engine (port 8006)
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

# 5. Prove the governed execution spine
make smoke-control-plane
```

Services available at:
- Orchestrator API: http://localhost:8000/docs
- Governance API:   http://localhost:8001/docs
- Gateway API:      http://localhost:8002/docs
- Audit API:        http://localhost:8003/docs
- Approval API:     http://localhost:8004/docs
- Policy API:       http://localhost:8005/docs
- Evidence API:     http://localhost:8006/docs
- Domain Agents:    http://localhost:8010
- Vault:            http://localhost:8200
- NATS monitoring:  http://localhost:8222
- Prometheus:       http://localhost:9090
- Grafana:          http://localhost:3001
- OTEL collector:   http://localhost:4318

On Windows without `make`, use the direct `python -m pip`, `python -m pytest`, and `docker compose` commands in [docs/INSTALL.md](docs/INSTALL.md).

The React operator UI is a separate Vite app under `ui/`:

```bash
cd ui
npm install
npm run dev
```

By default Vite uses `http://localhost:3000`. If that port is unavailable or
reserved, run Vite on another local port, for example:

```bash
npm exec vite -- --host 127.0.0.1 --port 3400
```

The Docker smoke check validates service health, a read-only T0 orchestration,
server-side execution token persistence, gateway execution by `token_id`, audit
chain integrity, and fail-closed token issuance for approval-required requests.

The public GitHub Pages demo can run without live backend services by building
the UI in static demo mode:

```bash
npm --prefix ui run build:demo
```

Demo mode uses deterministic sample health, request, approval, audit, history,
and settings data. To connect the same UI to hosted APIs, set
`VITE_EAAP_DEMO_MODE=false` and configure the service URLs shown in
`ui/.env.github-pages.example`.

PostgreSQL schema evolution is tracked through SQL migrations in
`deployments/docker/postgres/migrations/`. Validate migration ordering with:

```bash
python scripts/validate_postgres_migrations.py
```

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
├── agents/              Domain agent framework + 12 built-in domains (EAAP-ARCH-001)
├── audit/               Immutable audit service (GR-008)
├── approval-workflow/   Persistent approval queue and token issuance
├── policy-engine/       Organisational policy enforcement
├── evidence-engine/     RAG/vector knowledge retrieval
├── api/                 OpenAPI contracts
├── docs/
│   ├── adr/             Architecture Decision Records (ADR-001 to ADR-010)
│   ├── hld/             High Level Design (EAAP-ARCH-005-HLD)
│   ├── threat-model/    EAAP-THREAT-MODEL-001 (9 threat categories)
│   ├── release/         Release readiness records
│   ├── runbooks/        Operational runbooks
│   └── trust/           Current trust model documentation
├── security/
│   └── rbac/            RBAC model (roles, permissions, tier requirements)
├── deployments/
│   ├── docker/          Dockerfiles + postgres init + prometheus config
│   └── kubernetes/      K8s scaffold for services and local stateful dependencies
├── examples/
│   └── workflows/       Nutanix cluster expansion end-to-end workflow
├── ui/                  React operator control panel
└── tests/               Integration + E2E test suites
```

---

## Phase Delivery

| Phase | Status | Key Deliverables |
|-------|--------|-----------------|
| 1 | **Complete** | Shared models, Governance Engine (GR-001–011), Orchestration Pipeline (EAAP-ARCH-003), Execution Gateway, HTTP Domain Agent Registry, persisted history/search, Docker stack, ADRs, Tests (83 pass) |
| 2 | **Implemented** | 12 domain agents, Policy Engine wiring, Evidence Engine/Qdrant wiring, PostgreSQL request/response/approval persistence, NATS delegation/response events, audit chain persistence, ServiceNow/Jira write-back hooks, vendor telemetry adapter boundaries |
| 3 | **Complete** | Enterprise React UI with overview, request intake, history search, approval queue, audit explorer, readiness, and settings views; runtime configuration diagnostics; Prometheus/Grafana metrics coverage; complete Kubernetes base scaffold; Vault configuration boundary; NetworkPolicy/mTLS-ready deployment posture |
| 4 | **Implemented** | Production RBAC enforcement layer, tenant-scoped access checks, approval-tier authorization, HS256 JWT/trusted-header identity, Vault secret reference resolver, production enforcing overlay, mTLS ingress scaffold, Pod Security labels |
| 5 | **Implemented** | Signed evidence ingestion provenance, Prometheus SLO alert rules, backup/restore scripts and runbook, SLO/alert response runbook, Phase 5 operational artifact tests |

---

## Domain Agent Registry

The orchestrator can now delegate to real domain agents over HTTP. Configure
`EAAP_DOMAIN_AGENT_ENDPOINTS` as either JSON or comma-separated mappings:

```text
EAAP_DOMAIN_AGENT_ENDPOINTS={"vmware":"http://vmware-agent:8080/recommend","netapp":"http://netapp-agent:8080/recommend","commvault":"http://commvault-agent:8080/recommend"}
EAAP_DOMAIN_AGENT_TIMEOUT_SECONDS=10
EAAP_AGENT_INSTRUCTION_DIR=./agents/instructions
```

Agent endpoint contract:

- Request: `POST /recommend` with `{ "domain": "<domain>", "request": <OrchestrationRequest> }`
- Headers: `X-Correlation-ID`, `X-EAAP-Domain`, `X-EAAP-Tenant-ID`, `X-EAAP-Submitted-By`
- Response: canonical `DomainRecommendation` JSON, either directly or wrapped as `{ "recommendation": { ... } }`

If no endpoints are configured, the orchestrator keeps using deterministic local
stub recommendations for development. If endpoints are configured but a selected
domain is missing, delegation fails closed instead of silently inventing an
assessment.

The Docker stack includes `eaap-agents` on `http://localhost:8010`. It exposes:

- `GET /health`
- `GET /capabilities`
- `POST /recommend`

To use an external instruction library, set `EAAP_AGENT_INSTRUCTION_DIR` in
`.env` to the folder containing files such as `Nutanix Design & Operations
Assistant.txt`, `vSphere Design & Operations Assistant.txt`, and `Commvault
Design & Operations Assistant.txt`. The service attaches instruction profile
metadata, including SHA-256 digest and filename, to each recommendation without
echoing the full prompt text.

---

## Identity Enforcement

Local development defaults to advisory RBAC unless `EAAP_RBAC_MODE=enforcing`
is set. Production-like values of `EAAP_ENV` (`prod`, `production`, `stage`,
`staging`, or `uat`) default to enforcing mode when `EAAP_RBAC_MODE` is unset.
In enforcing mode, protected endpoints require a verified HS256 bearer JWT,
explicit trusted proxy identity headers, or a valid `X-EAAP-Service` and
`X-EAAP-Service-Token` pair for service-to-service calls. Identities must carry
a subject, tenant, and EAAP role or mapped group.

---

## Production Readiness Artifacts

Phases 4 through 8 are tracked in `docs/PHASE_4_8_IMPLEMENTATION.md`. The
newer demo, hosted API, identity, connector, evidence, Kubernetes, and release
evidence work is tracked in `docs/PHASE_6_12_IMPLEMENTATION.md`. The production
validation gates are:

```bash
python scripts/validate_kubernetes_manifests.py
python scripts/validate_production_runtime.py
```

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
