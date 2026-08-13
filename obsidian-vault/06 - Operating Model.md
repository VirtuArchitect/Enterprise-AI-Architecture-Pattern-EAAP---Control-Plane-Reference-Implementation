# Operating Model

Tags: #eaap #operations #governance

## Core Model

EAAP operates through a governed lifecycle:

```text
Request -> Recommend -> Govern -> Approve -> Execute -> Audit
```

## Request Intake

Operators submit:

- Intent
- Tenant
- User
- Environment
- Urgency
- Optional change request
- Accountability owner
- Maintenance window
- Requested domains or domain routing context

## Governance

Every request is evaluated against GR-001 to GR-011:

- GR-001 Governance before action
- GR-002 Evidence classification required
- GR-003 Confidence quantified
- GR-004 Human approval above threshold
- GR-005 Conflicts resolved before execution
- GR-006 Conservative path on uncertainty
- GR-007 Automation Gateway sole execution interface
- GR-008 Immutable audit trail
- GR-009 Rollback plan required
- GR-010 Domain isolation
- GR-011 Accountability domain named

## Approval Tiers

| Tier | Meaning | Approvers |
|---|---|---:|
| T0 | Automated, governed, low blast radius | 0 |
| T1 | Low/medium risk human approval | 1 |
| T2 | Higher risk, multi-approver | 2 |
| T3 | CAB/platform impact | 3 |

## Audit Chain

The audit repository stores sealed events. Each event records:

- Event ID
- Correlation ID
- Tenant
- Actor
- Event type
- Payload
- Previous hash
- Current hash

This creates a tamper-evident event chain for orchestration steps.

## UI Fields

- Search: tenant-scoped lookup across correlation ID, change request, user, intent, decision, and verdict.
- Tenant: logical customer/business boundary used for persistence and history filtering.
- User: submitted-by actor used for accountability, audit context, approval ownership, and execution token authorization.

