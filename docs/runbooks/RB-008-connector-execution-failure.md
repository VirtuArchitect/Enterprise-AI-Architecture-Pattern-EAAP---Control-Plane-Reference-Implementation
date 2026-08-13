# RB-008: Connector Execution Failure And Partial Change Recovery

**Document ID:** EAAP-CP-RB-008
**Version:** 1.0
**Date:** 2026-08-12

## Purpose

Respond to execution gateway, connector contract, vendor adapter, dry-run, or
partial infrastructure change failures.

## Symptoms

- Gateway returns an execution error.
- Audit chain contains `EXECUTION_FAILED`.
- Mutating action succeeded partially in a vendor platform.
- Connector contract requirements were not met.
- External change ID, dry-run evidence, or rollback evidence is missing.

## Immediate Safety Actions

1. Stop further execution for the tenant, correlation ID, and target domain.
2. Preserve the execution token ID, idempotency key, action, parameters, and
   output.
3. Retrieve and verify the audit chain.
4. Notify platform/SRE, governance owner, and affected domain owner.
5. Follow RB-003 if rollback is needed.

## Gateway Evidence Capture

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

## Connector Contract Review

Check the active connector contract:

```powershell
Get-Content config\connectors\enterprise-connectors.json
```

Confirm:

- Action is classified correctly as read-only or mutating.
- Mutating actions require rollback.
- `dry_run_required_for_mutation` is set for production connectors.
- `external_change_id_required` is set for production connectors.
- Owner team is named.

## Partial Change Recovery

1. Identify vendor task IDs or external change IDs.
2. Freeze related automation outside EAAP if needed.
3. Execute manual rollback steps from the rollback plan.
4. Run read-only validation after rollback.
5. Update the external change or incident record.
6. Record any connector contract changes needed to prevent recurrence.

## Unsupported Automation Boundary

The current reference gateway enforces token scope and rollback references, but
vendor mutation remains a site-owned adapter boundary. Do not claim automated
rollback or live-vendor execution support until the relevant adapter is
implemented, tested, and approved.

## Validation

```powershell
python scripts\smoke_control_plane.py --timeout 120 --request-timeout 120
python scripts\validate_production_runtime.py
```

## Closure Criteria

- Infrastructure state is restored or accepted by incident commander.
- Audit chain is verified.
- External change or incident is updated.
- Connector contract and policy pack impacts are reviewed.
- A regression test or runbook update is created when the failure mode is new.
