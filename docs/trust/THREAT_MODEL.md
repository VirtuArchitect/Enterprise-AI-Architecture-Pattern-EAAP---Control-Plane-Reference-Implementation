# EAAP Threat Model

## Scope

This threat model covers the EAAP control-plane path from orchestration request
intake through governance, approval, token issuance, gateway execution, and
audit-chain persistence.

## Primary Assets

- Tenant-scoped orchestration requests and responses.
- Approval decisions and approver identity.
- Execution tokens and rollback-plan references.
- Audit-chain records and event hashes.
- Service credentials, JWT signing secrets, and trusted proxy headers.

## Trust Boundaries

- Browser/operator to public API ingress.
- Ingress or identity proxy to EAAP services.
- Orchestrator to policy, evidence, approval, audit, and gateway services.
- Gateway to vendor/domain connectors.
- Services to PostgreSQL, NATS, Vault, and Qdrant.

## Top Risks And Controls

- Spoofed operator identity: enforcing mode requires JWT, trusted proxy headers,
  or service token authentication with subject, tenant, and role.
- Cross-tenant direct-object access: protected routes call tenant enforcement
  before reading or executing tenant-scoped data.
- Client-forged execution authority: gateway accepts token IDs and loads the
  persisted server-side token before claiming execution.
- Unauthorized mutation: approvals, token state, allowed actions, rollback
  references, and connector contracts are checked before gateway execution.
- Audit tampering: audit events are append-only and hash-chained; smoke tests
  verify chain integrity after execution.
- Weak production defaults: production-like `EAAP_ENV` values default to
  enforcing RBAC when no explicit mode is set.

## Residual Risks

- Enterprise OIDC/JWKS validation remains a planned integration beyond local
  HS256 JWT support.
- Vendor adapters are contract-gated but still require site-owned implementation
  and credential handling before live mutation.
- Rate limiting and replay protection should be enforced at ingress and, where
  possible, service level.
