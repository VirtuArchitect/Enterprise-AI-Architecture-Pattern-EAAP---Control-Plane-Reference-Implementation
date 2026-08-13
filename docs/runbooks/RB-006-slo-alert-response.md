# RB-006: SLO And Alert Response

**Document ID:** EAAP-CP-RB-006
**Version:** 1.1
**Date:** 2026-08-12

## Purpose

Define first response for EAAP control-plane SLO alerts.

## Initial SLOs

- Availability: 99.9% monthly for orchestrator, governance, approval workflow,
  audit, policy engine, evidence engine, execution gateway, and agents.
- API error budget: less than 2% 5xx responses over 10 minutes.
- Latency: p95 below 2 seconds for service API requests.
- Audit traceability: audit service unavailability is critical after 1 minute.
- Governance safety: gateway execution without valid persisted token is a
  critical incident.

## Alert Triage

1. Open Prometheus and service logs.
2. Identify whether the alert is single-service, dependency, or platform-wide.
3. Run `docker compose ps` or Kubernetes equivalent.
4. Check PostgreSQL, Qdrant, NATS, and Vault dependency status.
5. For audit alerts, pause mutating execution until traceability is restored.
6. For identity or tenant errors, follow `RB-007-identity-rbac-recovery.md`.
7. For gateway or connector errors, follow
   `RB-008-connector-execution-failure.md`.

## Synthetic Validation

After mitigation:

```powershell
python scripts\smoke_control_plane.py --timeout 120 --request-timeout 120
```

For production-like changes:

```powershell
python scripts\validate_production_runtime.py
```

## Escalation

- Critical service down: platform/SRE on-call.
- Audit unavailable or chain mismatch: platform/SRE plus governance owner.
- Repeated policy/evidence failures: governance owner plus domain owner.
- Gateway execution failures: platform/SRE plus automation owner.
- Identity enforcement failure: security owner plus platform/SRE.

## Closure Criteria

- Alert has cleared.
- Smoke test has passed.
- Audit chain exists and verifies for the synthetic correlation ID.
- Incident notes include cause, impact, correction, and follow-up owner.
- Any changed policy pack, connector contract, or identity setting is recorded.
