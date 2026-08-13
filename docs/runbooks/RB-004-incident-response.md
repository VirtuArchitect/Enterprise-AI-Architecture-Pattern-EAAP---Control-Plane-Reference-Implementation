# RB-004: Incident Response - AI Governance Incidents

**Document ID:** EAAP-CP-RB-004
**Version:** 1.1
**Date:** 2026-08-12

## Purpose

Classify and respond to EAAP governance, identity, evidence, connector, and
audit-chain incidents.

## Incident Classes

| Class | Description | Example |
|-------|-------------|---------|
| A | Confidence miscalibration | High confidence recommendation was wrong |
| B | Governance bypass attempt | Gateway called without approved token path |
| C | Evidence manipulation | Injected evidence changed a recommendation |
| D | Scope boundary violation | AI path attempted direct infrastructure access |
| E | Audit chain tampering | Hash mismatch detected in audit chain |
| F | Identity or tenant violation | Wrong tenant or role accepted or suspected |
| G | Connector execution failure | Mutating action partially failed |

## Immediate Response

1. Stop further execution for affected tenant, correlation ID, or change.
2. Preserve correlation IDs, token IDs, request payloads, and audit chains.
3. For Class C, D, or G, stop affected agent or connector services.
4. For Class E, isolate audit writes until integrity is understood.
5. Notify D2 governance owner and D3 platform operations owner.
6. Use RB-007 for identity issues and RB-008 for connector execution issues.

## Evidence Capture

```powershell
curl -H "X-EAAP-User: auditor@enterprise.com" `
  -H "X-EAAP-Tenant: tenant-default" `
  -H "X-EAAP-Roles: auditor" `
  "http://localhost:8003/v1/audit/events/{correlation_id}/chain?tenant_id=tenant-default"

curl -X POST `
  -H "X-EAAP-User: security@enterprise.com" `
  -H "X-EAAP-Tenant: tenant-default" `
  -H "X-EAAP-Roles: security-admin" `
  http://localhost:8003/v1/audit/events/{correlation_id}/verify
```

## Governance Review

1. Retrieve orchestration result:

```powershell
curl -H "X-EAAP-User: auditor@enterprise.com" `
  -H "X-EAAP-Tenant: tenant-default" `
  -H "X-EAAP-Roles: auditor" `
  "http://localhost:8000/v1/orchestrate/{correlation_id}?tenant_id=tenant-default"
```

2. Review policy violations, evidence class, confidence, approval tier, and
   rollback plan.
3. Confirm active policy pack and connector contract from configuration.
4. Check whether production was running with `EAAP_ENV=production` and
   `EAAP_RBAC_MODE=enforcing`.

## Recovery Validation

Before reopening execution:

```powershell
python scripts\validate_production_runtime.py
python scripts\smoke_control_plane.py --timeout 120 --request-timeout 120
```

## Closure Criteria

- Incident class and root cause documented.
- Affected change, tenant, token, and correlation IDs recorded.
- Audit chain verified or exception accepted by governance owner.
- Policy pack, connector contract, or identity configuration updates assigned.
- Follow-up test added for the failure mode where practical.
