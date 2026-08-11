# EAAP Control Plane

Enterprise AI Architecture Pattern (EAAP) - control-plane reference implementation.

EAAP is an architecture pattern for placing deterministic governance, evidence,
approval, and execution controls around probabilistic AI reasoning. The model is
treated as a replaceable reasoning component inside a governed system, not as the
system itself.

> The model does not constitute the system.

This repository is an active, production-oriented reference implementation. It is
not presented as a production-ready enterprise platform or a certified standard.
See [STATUS.md](STATUS.md) for the current maturity boundary.

## What This Is

The EAAP Control Plane demonstrates a governed Plan-Approve-Execute-Audit model:

- governance rule evaluation for GR-001 to GR-011
- orchestration pipeline for structured enterprise intents
- domain-agent framework and reference domain agents
- execution gateway with token validation and action allowlists
- approval workflow with approved-token issuance scaffolding
- audit service and tamper-evident audit utilities
- RBAC model, threat model, ADRs, runbooks, and HLD documentation
- Docker, Kubernetes, observability, and UI scaffolding for reference deployment

It is not a chatbot, autonomous infrastructure operator, or direct AI execution
interface. The AI layer must not directly access operational infrastructure.

## Core Principle

AI may reason and recommend. Deterministic controls govern whether a
recommendation may proceed. Humans retain authority and accountability.
Controlled gateways execute.

## Architecture

EAAP is structured as a six-layer control-plane pattern:

```text
Layer 1: Orchestration        -> eaap-orchestrator
Layer 2: Governance           -> eaap-governance
Layer 3: Domain Intelligence  -> eaap-agents
Layer 4: Knowledge/Evidence   -> eaap-evidence-engine
Layer 5: Execution            -> eaap-execution-gateway
Layer 6: Audit/Traceability   -> eaap-audit
```

Reference diagram:
[docs/assets/eaap-control-plane-architecture.mmd](docs/assets/eaap-control-plane-architecture.mmd)

## Execution Safety Model

All infrastructure-modifying actions are intended to follow:

```text
PLAN -> APPROVE -> EXECUTE -> AUDIT

PLAN:    Orchestrator produces recommendation and rollback metadata.
APPROVE: Human approval is applied by approval tier.
EXECUTE: Execution Gateway validates token scope, allowlist, and rollback controls.
AUDIT:   Audit service records tamper-evident operational events.
```

Governance of action is separated from governance of output. Probabilistic
reasoning can propose a path; deterministic execution authority decides whether
that path may become operational action.

## Implemented and Evidenced Today

The current repository includes working evidence for:

- governance evaluator covering GR-001 to GR-011
- execution token validator enforcing actor/tenant/resource scope, allowlists, approval state, expiry, and rollback reference checks
- orchestration pipeline with Phase 1 keyword/domain routing and governance evaluation
- domain-agent framework with multiple reference domain agents
- Nutanix cluster expansion example workflow
- Docker Compose service stack
- OpenAPI contract for the orchestrator
- RBAC model and Vault policy scaffolding
- threat model, ADRs, HLD, and operational runbooks
- React/Vite operator UI scaffold
- CI checks for Python tests, lint, OpenAPI validation, security scan, and UI build

Current unit test evidence:

```bash
python -m pytest governance/tests/ execution-gateway/tests/ approval-workflow/tests/ -q
# 36 passed
```

## Quick Start

```bash
# 1. Install dependencies
make install

# 2. Run tests
make test

# 3. Run the example workflow
make example

# 4. Start the local stack
cp .env.example .env
make up
```

Services:

- Orchestrator API: http://localhost:8000/docs
- Governance API: http://localhost:8001/docs
- Gateway API: http://localhost:8002/docs
- Audit API: http://localhost:8003/docs
- Prometheus: http://localhost:9090
- Grafana: http://localhost:3001

## Governing Rules

The Phase 1 governance evaluator implements GR-001 to GR-011 and is covered by
unit tests.

| Rule | Description | Current behaviour |
| --- | --- | --- |
| GR-001 | Governance before action | Blocking |
| GR-002 | Evidence must be classified | Blocking / warning by evidence quality |
| GR-003 | Confidence must be quantified | Blocking / escalation by threshold |
| GR-004 | Human approval above threshold | Escalates to approval workflow |
| GR-005 | Conflicts resolved before execution | Blocking |
| GR-006 | Conservative path when uncertainty exists | Escalates |
| GR-007 | Automation Gateway is sole execution interface | Blocking |
| GR-008 | Audit trail required | Blocking |
| GR-009 | Rollback plan required before execution | Blocking |
| GR-010 | Domain isolation | Warning / investigation signal |
| GR-011 | Accountability domains named | Warning / governance signal |

## Repository Structure

```text
shared/              Canonical models, enums, confidence, audit utilities
orchestrator/        EAAP-ARCH-003 decision pipeline and API service
governance/          GR-001 to GR-011 evaluator and API service
execution-gateway/   Token validation and controlled execution gateway
approval-workflow/   Approval request and decision workflow service
agents/              Domain-agent framework and reference domain agents
audit/               Audit API and audit repository
policy-engine/       Organisational policy engine scaffold
evidence-engine/     Evidence ingestion and retrieval scaffold
api/                 OpenAPI contracts
docs/                ADRs, HLD, runbooks, threat model, diagrams
security/            RBAC model and Vault policy
deployments/         Docker Compose, Dockerfiles, Kubernetes manifests
examples/            Reference workflows
sdk/                 Agent plugin SDK scaffold
ui/                  React/Vite operator UI scaffold
```

## Documentation

- [STATUS.md](STATUS.md) - current maturity and evidence matrix
- [docs/INSTALL.md](docs/INSTALL.md) - installation guide
- [docs/hld/EAAP-ARCH-005-HLD.md](docs/hld/EAAP-ARCH-005-HLD.md) - high-level design
- [docs/threat-model/EAAP-THREAT-MODEL-001.md](docs/threat-model/EAAP-THREAT-MODEL-001.md) - threat model
- [docs/adr/](docs/adr/) - architecture decision records
- [docs/runbooks/](docs/runbooks/) - operational runbooks

## Framework Alignment

This implementation is aligned with:

- EAAP v1.0, published preprint, May 2026
- EAAP-DEF-001 v1.0
- EAAP-DEF-001-AMD-001 v1.3
- EAAP-ARCH-001/002/003/003A/004/005/006
- EAAP-CORE-001
- EAAP-OPS-001 v1.1

## Claims Boundary

This repository demonstrates an architecture-to-implementation path. It does not
claim empirical enterprise validation, certification, formal proof, production
hardening, or industry-standard status.
