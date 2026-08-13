# Phase Status and Roadmap

Tags: #eaap #roadmap #phase-status

## Phase 1 - Complete

Delivered:

- Shared canonical models and enums.
- Governance Engine rules GR-001 to GR-011.
- Orchestration Pipeline.
- Execution Gateway safety model.
- Initial audit model.
- Docker development stack.
- Architecture Decision Records.
- Baseline automated tests.

## Phase 2 - Implemented

Delivered:

- 12 domain agents through `eaap-agents`.
- Real HTTP domain registry from orchestrator to domain agents.
- Policy Engine wired into orchestration decisions.
- Evidence Engine and Qdrant retrieval wired into recommendation enrichment.
- PostgreSQL persistence for orchestration requests, responses, history/search, and approval requests.
- Persistent audit event chain for orchestration steps.
- Approval workflow persistence and UI approval queue.
- NATS event publication for async fan-out/fan-in observability.
- ServiceNow/Jira governance write-back hooks.
- Optional read-only vendor telemetry adapters.
- Enterprise UI refresh.

Status: complete for local/demo/integration validation.

## Phase 3 - Complete

Delivered:

- Enterprise Settings page in the UI.
- Masked runtime configuration diagnostics from the orchestrator.
- Browser-local operator defaults for tenant, user, default environment, urgency, approval filter, and history result limit.
- Complete Kubernetes base scaffold for all EAAP services.
- Prometheus/Grafana metrics coverage.
- Vault configuration boundary and NetworkPolicy/mTLS-ready deployment posture.

## Phase 4 - Implemented

Delivered:

- Shared RBAC/auth enforcement module.
- Advisory mode for local development and enforcing mode for production.
- HS256 bearer JWT validation when `JWT_SECRET_KEY` is configured.
- Trusted upstream identity header support for ingress/proxy integration.
- Tenant-scoped access checks for orchestration history, orchestration result lookup, approvals, audit, and gateway execution.
- Approval-tier authorization for T1/T2/T3 decisions.
- Settings mutation protected by `platform:config:manage`.
- Vault secret reference resolver using `vault:path#field` syntax.
- ServiceNow and Jira credentials can resolve from Vault references.
- Production Kubernetes overlay sets RBAC to enforcing, enables trusted proxy identity, uses Vault secret mode, and adds an mTLS-ready ingress scaffold.

Remaining:

- Vendor-specific execution connectors.
- Bidirectional ServiceNow/CAB lifecycle synchronization.
- Temporal or equivalent workflow engine for long-running automation.
- Plugin SDK marketplace and signed plugin packaging.
- Signed evidence/document ingestion pipeline.

## Phase 5 - Implemented

Delivered:

- Signed evidence ingestion provenance with optional enforcement.
- Production overlay requires signed evidence ingestion.
- Prometheus SLO alert rules for service availability, API error budget, latency, and audit availability.
- Docker Compose backup and restore scripts.
- Backup/restore runbook.
- SLO and alert response runbook.
- Operational artifact tests for alerts, backup scripts, runbooks, and mTLS ingress posture.
- Full validation expanded to 55 automated tests.

Remaining beyond Phase 5 implementation:

- Site-specific HA/performance testing against target infrastructure.
- Customer identity provider and tenant isolation certification.
- Compliance reporting packs tailored to the customer's controls.
- Red-team and adversarial testing.
- Disaster recovery exercise with measured RTO/RPO.
- Formal SRE handover and operational acceptance.
