# ADR-009: Kubernetes with Kustomize for Production Deployment

**Status:** Accepted  
**Date:** 2026-05-16  
**EAAP Document Reference:** EAAP-ARCH-006 v1.0 Pattern 2  

---

## Decision

Use Kubernetes with Kustomize overlays for production deployment. Docker Compose is retained for local development and air-gapped VM-based deployments.

## Rationale

- Kustomize is built into kubectl — no Helm version management complexity
- Base/overlay pattern enables dev/prod distinction without duplication
- Resource limits and security contexts defined in base manifests
- readOnlyRootFilesystem + no privilege escalation aligned with Zero Trust (EAAP-DEF-001-AMD-001)

## Security Hardening Applied

All containers:
- `runAsNonRoot: true` / `runAsUser: 1000`
- `readOnlyRootFilesystem: true`
- `allowPrivilegeEscalation: false`
- `capabilities: drop: ["ALL"]`

## Consequences

- Services deploy as 2-replica Deployments with rolling update strategy
- Production overlay scales replicas to 3 and sets WARNING log level
- Secrets managed via Vault + vault-agent sidecar (Phase 3 full wiring)
- NetworkPolicies (Phase 3) will restrict inter-service communication to declared routes only
