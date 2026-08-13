# Validation Record

Tags: #eaap #validation #tests

## Latest Validation

Date: 2026-05-28

Commands run:

```powershell
python -m py_compile orchestrator/src/eaap_orchestrator/domain_registry.py orchestrator/src/eaap_orchestrator/integration_clients.py agents/src/eaap_agents/main.py agents/src/eaap_agents/vendor_clients.py shared/src/eaap_shared/integrations/itsm.py approval-workflow/src/eaap_approval/routers/approval_router.py
```

Result: passed.

```powershell
ruff check orchestrator/src/eaap_orchestrator/domain_registry.py orchestrator/src/eaap_orchestrator/integration_clients.py agents/src/eaap_agents/main.py agents/src/eaap_agents/vendor_clients.py shared/src/eaap_shared/integrations/itsm.py approval-workflow/src/eaap_approval/routers/approval_router.py
```

Result: passed.

```powershell
python -m pytest
```

Result:

```text
38 passed
```

```powershell
docker compose config --services
```

Result: compose rendered successfully and included:

- `eaap-orchestrator`
- `eaap-governance`
- `eaap-execution-gateway`
- `eaap-audit`
- `eaap-approval-workflow`
- `eaap-policy-engine`
- `eaap-evidence-engine`
- `eaap-agents`
- `postgres`
- `nats`
- `qdrant`
- `vault`
- `prometheus`
- `grafana`
- `otel-collector`

Local warning:

```text
C:\Users\john\.docker\config.json: Access is denied
```

Interpretation: Docker could render the service graph; the warning is a local Docker config permission issue.

## Validation Meaning

This validates the code path and compose configuration. It does not prove production readiness. Production readiness requires Phase 3 controls such as real identity, secret storage, mTLS, service-level monitoring, backup/restore, and environment-specific integration testing.

