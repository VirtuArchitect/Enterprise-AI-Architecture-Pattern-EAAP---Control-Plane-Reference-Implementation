# EAAP Control Plane Status

This file records the current maturity boundary for the EAAP Control Plane
reference implementation. It is intended to keep public claims aligned with
implementation evidence.

## Summary

| Area | Status | Evidence / boundary |
| --- | --- | --- |
| EAAP architecture | Published architecture pattern | External paper/reference set, HLD, ADRs |
| Governance evaluator | Implemented | GR-001 to GR-011 evaluator with unit tests |
| Execution token validation | Implemented | Gateway token validator unit tests |
| Orchestration pipeline | Implemented, Phase 1 | Keyword/domain routing and inline governance evaluation |
| Domain-agent framework | Implemented, reference agents | Multiple reference agents; live platform integrations are not production validated |
| Nutanix workflow example | Implemented example | Local example workflow, not a live infrastructure execution proof |
| Approval workflow | Scaffolded / partial | Service and workflow model exist; persistence and enterprise approval integrations are not complete |
| Audit service | Scaffolded / partial | Audit API and tamper-evident utilities exist; end-to-end audit persistence needs validation |
| Policy engine | Scaffolded / partial | Policy service exists; organisational policy catalogue is not mature |
| Evidence engine | Scaffolded / partial | Ingestion/retrieval components exist; RAG provenance and confidence calibration remain open |
| UI | Scaffolded / prototype | React/Vite operator UI exists; not production hardened |
| Docker Compose | Implemented local stack | Local/development deployment path |
| Kubernetes manifests | Scaffolded | Manifests exist; production cluster validation not established |
| Vault integration | Scaffolded / dev-mode | Dev/local configuration present; production secret lifecycle not validated |
| mTLS / service mesh | Planned | Not yet implemented |
| ITSM integration | Partial / planned | Helper scaffolding exists; full ServiceNow/Jira integration is not complete |
| Temporal workflows | Experimental / planned | Workflow scaffold exists; not part of the verified Phase 1 path |
| Empirical enterprise validation | Not established | No production enterprise validation claim |
| Formal standard | No | Architecture/research work only |
| Certification framework | No | No certification claim |

## Verified Checks

The current baseline is expected to pass:

```bash
python -m pytest governance/tests/ execution-gateway/tests/ -q
python -m ruff check shared governance orchestrator execution-gateway agents audit approval-workflow policy-engine evidence-engine sdk
python -m bandit -r shared governance orchestrator execution-gateway agents audit approval-workflow policy-engine evidence-engine sdk -ll
npm --prefix ui run type-check
npm --prefix ui run build
```

## Claims To Avoid

Do not describe this repository as:

- production-ready
- production-grade
- certified
- formally proven
- peer reviewed
- an industry standard
- an autonomous infrastructure operator

Preferred wording:

- active reference implementation
- production-oriented reference implementation
- EAAP control-plane reference implementation
- governance-oriented architecture for controlled agentic AI systems

## Next Alignment Work

- Add broader integration tests for orchestration, approval, audit, and gateway flows.
- Add live Docker Compose smoke evidence.
- Validate Kubernetes manifests in a real cluster.
- Replace in-memory service stores with validated PostgreSQL paths where applicable.
- Add signed evidence/provenance handling to the evidence engine.
- Add mTLS/service-mesh deployment controls.
- Add UI screenshots and accessibility checks.
