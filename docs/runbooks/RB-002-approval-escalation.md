# RB-002: Approval Escalation And Stale Approval Management

**Document ID:** EAAP-CP-RB-002
**Version:** 1.1
**Date:** 2026-08-12

## Purpose

Operate approval queues, handle stale approvals, and respond when an execution
token must not be used after approval.

## Approval Tier Windows

| Tier | Window | Required Approvers | Escalation Path |
|------|--------|--------------------|-----------------|
| T0 | Automated | 0 | None |
| T1 | 24 hours | 1 | Escalate to T2 approvers |
| T2 | 48 hours | 2 | Escalate to T3 |
| T3 | 72 hours | 3 | CAB or senior governance review |

## View Pending Approvals

```powershell
curl -H "X-EAAP-User: approver@enterprise.com" `
  -H "X-EAAP-Tenant: tenant-default" `
  -H "X-EAAP-Roles: approver-tier2" `
  "http://localhost:8004/v1/approvals/?tenant_id=tenant-default&tier=T2"
```

UI path:

```text
http://localhost:3000/approvals
```

## Decide An Approval

```powershell
curl -X POST `
  -H "Content-Type: application/json" `
  -H "X-EAAP-User: approver@enterprise.com" `
  -H "X-EAAP-Tenant: tenant-default" `
  -H "X-EAAP-Roles: approver-tier2" `
  -d '{"approval_id":"{approval_id}","decided_by":"approver@enterprise.com","decision":"APPROVED","notes":"Reviewed evidence and rollback plan"}' `
  http://localhost:8004/v1/approvals/{approval_id}/decide
```

In enforcing mode, replace trusted headers with a verified bearer JWT unless the
request is behind an approved identity proxy.

## Manually Expire Stale Approvals

```powershell
curl -X POST `
  -H "X-EAAP-User: admin@enterprise.com" `
  -H "X-EAAP-Tenant: tenant-default" `
  -H "X-EAAP-Roles: platform-admin" `
  http://localhost:8004/v1/approvals/admin/expire-stale
```

## Conditional Override Review

When `conditional_override_applicable=true`:

1. Review aggregate confidence and lowest evidence class.
2. Confirm compensating controls or additional evidence.
3. Confirm rollback steps and affected resources.
4. Record the review rationale in approval notes.
5. Escalate to the next tier if evidence is incomplete or stale.

Do not approve conditional override requests based only on the AI summary.

## Execution Token Hold Or Revocation

Current supported behavior:

- Do not call the gateway with the issued `token_id`.
- Pause the change request or external CAB ticket.
- If the token has already been used, treat the event as an execution incident
  and follow `RB-008-connector-execution-failure.md`.
- Verify the audit chain for the correlation ID.

Unsupported stale endpoint:

```text
POST /v1/execute/tokens/{token_id}/revoke
```

That endpoint is not implemented in the current gateway. Do not use it in
operations until a token revocation API is added and tested.

## CAB Integration

When `change_request_id` is present, EAAP can push governance context to the
configured ITSM connector. CAB approval does not replace EAAP approval quorum;
both controls must be satisfied where policy requires them.
