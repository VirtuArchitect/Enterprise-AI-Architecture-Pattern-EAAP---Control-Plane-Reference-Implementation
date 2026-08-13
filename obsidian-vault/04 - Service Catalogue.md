# Service Catalogue

Tags: #eaap #services

| Service | Port | Path | Responsibility |
|---|---:|---|---|
| Orchestrator | 8000 | `orchestrator/` | Central orchestration pipeline and history/search API |
| Governance | 8001 | `governance/` | GR-001 to GR-011 rule evaluation |
| Execution Gateway | 8002 | `execution-gateway/` | Sole execution interface and token validation |
| Audit | 8003 | `audit/` | Immutable chained audit events |
| Approval Workflow | 8004 | `approval-workflow/` | Persistent approval requests and decisions |
| Policy Engine | 8005 | `policy-engine/` | Organisational policy violations |
| Evidence Engine | 8006 | `evidence-engine/` | Evidence retrieval and ingestion |
| Domain Agents | 8010 | `agents/` | 12 domain recommendations through `/recommend` |
| PostgreSQL | 5432 | `deployments/docker/postgres/init.sql` | Persistent data store |
| NATS | 4222 / 8222 | `shared/src/eaap_shared/messaging/bus.py` | JetStream event bus |
| Qdrant | 6333 / 6334 | Docker image | Vector store for evidence retrieval |
| Vault | 8200 | `deployments/docker/vault/` | Local dev secrets service |
| Prometheus | 9090 | `deployments/docker/prometheus/` | Metrics collection |
| Grafana | 3001 | `deployments/docker/grafana/` | Dashboards |
| React UI | 3000 | `ui/` | Enterprise operator console |

## Domain Agents

The bundled agent service supports:

- Nutanix
- VMware
- NetApp
- Commvault
- Windows
- RHEL
- Network
- Security
- Identity
- Database
- Kubernetes
- Automation

Each agent returns a canonical `DomainRecommendation` with:

- Domain
- Recommendation
- Rationale
- Confidence score
- Evidence bundle
- Approval tier
- Blast radius
- Preconditions
- Rollback steps
- Metadata

## Important APIs

- `POST /v1/orchestrate/`
- `GET /v1/orchestrate?tenant_id=...&q=...`
- `GET /v1/orchestrate/{correlation_id}`
- `GET /v1/approvals/`
- `POST /v1/approvals/{approval_id}/decide`
- `GET /v1/audit/events`
- `POST /v1/evidence/retrieve`
- `POST /v1/evidence/ingest`
- `POST /v1/policy/evaluate`

