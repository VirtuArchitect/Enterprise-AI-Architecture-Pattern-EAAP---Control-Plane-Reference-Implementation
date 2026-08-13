# Open Production Work

Tags: #eaap #production #backlog

## Required Before Production

- Configure enterprise OIDC claims/groups and production signing/verification policy.
- Replace sample Kubernetes secrets with enterprise secret injection.
- Configure real TLS certificates, client CA, DNS name, and ingress controller for the mTLS ingress scaffold.
- Decide whether to add service mesh mTLS for service-to-service traffic.
- Convert Kubernetes scaffold to site-owned Helm or GitOps packaging if required.
- Configure production PostgreSQL with backups and restore testing.
- Configure production Qdrant with evidence corpus lifecycle controls.
- Configure NATS JetStream retention and backup policy.
- Configure ServiceNow/Jira service accounts and field mappings.
- Configure real vendor endpoints and tokens.
- Define safe execution connector contracts before enabling infrastructure mutation.
- Replace local HMAC evidence signing with enterprise document-signing or PKI process if required.
- Tune SLO thresholds and alert routes to the customer operating model.
- Run load, failure, and red-team testing.

## Known Implementation Boundaries

- Vendor integrations are read-only telemetry adapters until execution connectors are explicitly designed and approved.
- NATS provides event fan-out and durable observability, while HTTP remains the authoritative request/response path.
- Kubernetes manifests now cover the full platform scaffold; site-specific storage, ingress, certificates, and secret injection are still required.
- ServiceNow write-back updates governance notes, but full bidirectional CAB lifecycle synchronization remains future work.

## Recommended Next Build Order

1. Enterprise identity provider wiring and group claim validation.
2. Vault secret injection and rotation procedure.
3. ServiceNow bidirectional CAB workflow.
4. Vendor-specific execution connectors.
5. HA/performance validation.
6. Red-team and DR certification.
