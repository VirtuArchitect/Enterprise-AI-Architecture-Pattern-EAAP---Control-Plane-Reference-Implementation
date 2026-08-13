# RB-003: Execution Rollback Procedures

**Document ID:** EAAP-CP-RB-003
**Version:** 1.1
**Date:** 2026-08-12
**Governing Rules:** GR-009, GR-008

## Purpose

Verify rollback readiness before execution and guide operators through manual
rollback when a connector action causes an unexpected outcome.

## Current Support Boundary

All issued execution tokens reference a `rollback_plan_id`, and the gateway
requires rollback references for mutating actions. The current gateway does not
provide an automated rollback endpoint.

Unsupported stale endpoint:

```text
POST /v1/execute/tokens/{token_id}/rollback
```

Do not use this endpoint until an implementation and tests are added.

## Pre-Execution Verification

Before approving or executing a mutating action:

1. Confirm the connector contract marks the action as mutating.
2. Confirm `rollback_steps` are present and specific.
3. Confirm target resources are identifiable.
4. Confirm dry-run or validation evidence is attached where available.
5. Confirm an external change ID exists when the connector contract requires it.
6. Confirm audit chain and approval quorum are available.

## Manual Rollback Procedure

1. Stop further gateway execution for the affected tenant/change.
2. Capture the correlation ID, token ID, action, target domain, and output.
3. Retrieve the audit chain:

```powershell
curl -H "X-EAAP-User: auditor@enterprise.com" `
  -H "X-EAAP-Tenant: tenant-default" `
  -H "X-EAAP-Roles: auditor" `
  "http://localhost:8003/v1/audit/events/{correlation_id}/chain?tenant_id=tenant-default"
```

4. Follow domain-specific rollback steps from the original recommendation and
   rollback plan.
5. Update the external change ticket with rollback start, actions, and outcome.
6. Verify post-rollback state using read-only validation.
7. Verify audit-chain integrity:

```powershell
curl -X POST `
  -H "X-EAAP-User: security@enterprise.com" `
  -H "X-EAAP-Tenant: tenant-default" `
  -H "X-EAAP-Roles: security-admin" `
  http://localhost:8003/v1/audit/events/{correlation_id}/verify
```

## Domain Examples

Nutanix:

- Restore from pre-change snapshot if available.
- Validate cluster health through Prism or approved read-only checks.
- Record Prism task IDs and cluster UUIDs.

Kubernetes:

- Use `kubectl rollout undo` or `helm rollback` as approved by the change plan.
- Validate rollout status and workload health.
- Record namespace, workload, release, and revision.

VMware:

- Revert snapshot or reverse the approved vCenter task.
- Validate VM, datastore, host, and cluster health.
- Record vCenter task IDs and object references.

## Closure Checklist

- [ ] Target resources restored or accepted by incident commander.
- [ ] Read-only validation evidence captured.
- [ ] External change or incident updated.
- [ ] Audit chain verified.
- [ ] Follow-up owner assigned for connector or policy improvement.
