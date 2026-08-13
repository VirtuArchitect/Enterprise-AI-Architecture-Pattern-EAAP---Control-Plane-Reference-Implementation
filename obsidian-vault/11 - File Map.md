# File Map

Tags: #eaap #file-map

## Core Services

- `orchestrator/src/eaap_orchestrator/pipelines/orchestration_pipeline.py`
- `orchestrator/src/eaap_orchestrator/routers/orchestrator_router.py`
- `orchestrator/src/eaap_orchestrator/domain_registry.py`
- `orchestrator/src/eaap_orchestrator/integration_clients.py`
- `governance/src/eaap_governance/engine.py`
- `policy-engine/src/eaap_policy/policies.py`
- `evidence-engine/src/eaap_evidence/retriever.py`
- `approval-workflow/src/eaap_approval/routers/approval_router.py`
- `audit/src/eaap_audit/repository.py`
- `execution-gateway/src/eaap_gateway/gateway.py`

## Shared Foundations

- `shared/src/eaap_shared/models.py`
- `shared/src/eaap_shared/enums.py`
- `shared/src/eaap_shared/confidence.py`
- `shared/src/eaap_shared/audit.py`
- `shared/src/eaap_shared/messaging/bus.py`
- `shared/src/eaap_shared/db/repositories/`
- `shared/src/eaap_shared/integrations/itsm.py`

## UI

- `ui/src/App.tsx`
- `ui/src/pages/RequestPage.tsx`
- `ui/src/pages/HistoryPage.tsx`
- `ui/src/pages/ApprovalsPage.tsx`
- `ui/src/pages/AuditPage.tsx`
- `ui/src/pages/DashboardPage.tsx`
- `ui/src/api/client.ts`

## Runtime

- `docker-compose.yml`
- `.env.example`
- `deployments/docker/`
- `deployments/docker/postgres/init.sql`
- `deployments/kubernetes/`

## Tests

- `governance/tests/test_governance_engine.py`
- `execution-gateway/tests/test_token_validator.py`
- `approval-workflow/tests/test_approval_workflow.py`
- `orchestrator/tests/test_domain_registry.py`
- `orchestrator/tests/test_orchestration_pipeline.py`
- `agents/tests/test_agent_service.py`

