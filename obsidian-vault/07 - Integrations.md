# Integrations

Tags: #eaap #integrations #servicenow #qdrant #nats

## Domain Agent Registry

The orchestrator uses `EAAP_DOMAIN_AGENT_ENDPOINTS` to route requests to domain agents.

Example:

```text
EAAP_DOMAIN_AGENT_ENDPOINTS=nutanix=http://eaap-agents:8010/recommend,vmware=http://eaap-agents:8010/recommend
EAAP_DOMAIN_AGENT_TIMEOUT_SECONDS=10
```

When not configured, the orchestrator can fall back to local deterministic recommendations for development.

## Evidence Engine and Qdrant

The Evidence Engine retrieves grounding evidence from Qdrant.

Environment:

```text
EVIDENCE_SERVICE_URL=http://localhost:8006
QDRANT_URL=http://localhost:6333
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
```

Use:

- Ingest documents through `POST /v1/evidence/ingest`.
- Retrieve evidence through `POST /v1/evidence/retrieve`.
- Orchestrator enriches domain recommendations with retrieved evidence.

## Policy Engine

Environment:

```text
POLICY_SERVICE_URL=http://localhost:8005
```

Use:

- Orchestrator calls `POST /v1/policy/evaluate`.
- Blocking violations can turn a governance result into a BLOCK verdict.

## NATS

Environment:

```text
NATS_URL=nats://localhost:4222
```

Important subjects:

- `eaap.orchestration.request`
- `eaap.orchestration.response`
- `eaap.domain.{domain}.delegate`
- `eaap.domain.{domain}.response`
- `eaap.approval.request`
- `eaap.approval.decision`
- `eaap.execution.token.issued`
- `eaap.audit.event`

Current implementation publishes durable events. The synchronous HTTP path remains the authoritative control flow.

## ServiceNow

Environment:

```text
ITSM_PROVIDER=servicenow
SERVICENOW_URL=https://your-instance.service-now.com
SERVICENOW_USERNAME=<service-account>
SERVICENOW_PASSWORD=<secret>
```

Use:

- Include `change_request_id` on the orchestration request.
- Orchestrator writes the governance decision to the ServiceNow change request work notes.
- CAB approval does not replace EAAP approval tiers. Both can be required.

## Jira

Environment:

```text
ITSM_PROVIDER=jira
JIRA_URL=https://your-domain.atlassian.net
JIRA_USER_EMAIL=<service-account-email>
JIRA_API_TOKEN=<token>
```

Use:

- Governance summaries can be posted as Jira issue comments.

## Vendor Telemetry Adapters

Optional read-only vendor endpoints can be configured per domain:

```text
EAAP_VENDOR_NUTANIX_HEALTH_URL=https://prism.example.local/api/nutanix/v3/clusters/list
EAAP_VENDOR_NUTANIX_TOKEN=<token>
```

These adapters add live reachability/context metadata to recommendations. They do not execute infrastructure changes.

