# RB-003: Execution Rollback Procedures

**Document ID:** EAAP-CP-RB-003  
**Version:** 1.0  
**Date:** 2026-05-16  
**Governing Rules:** GR-009, GR-008  

---

## Overview

All execution tokens reference a `rollback_plan_id`. This runbook describes how to initiate, execute, and verify rollbacks.

---

## Pre-Execution Verification (Operator)

Before approving any T2/T3 request, verify:
1. `rollback_steps` are present in the domain recommendation
2. Rollback steps reference specific commands or procedures (not vague)
3. `rollback_validation_steps` confirm the rollback restores expected state
4. `estimated_rollback_duration_seconds` is realistic

---

## Initiating a Rollback

### Via Gateway API

```bash
curl -X POST \
  -H "Authorization: Bearer $OPERATOR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "token_id": "{token_id}",
    "reason": "Execution produced unexpected outcome",
    "initiated_by": "operator@enterprise.com"
  }' \
  http://localhost:8002/v1/execute/tokens/{token_id}/rollback
```

### Manual Domain-Specific Rollback

For each domain, the rollback steps are in `DomainRecommendation.rollback_steps`.

**Nutanix example:**
```bash
# 1. Identify snapshot created before operation
# (step from rollback_steps[0])
# 2. Restore VM from snapshot via Prism Central
# 3. Verify cluster health: acli host.list
```

**Kubernetes example:**
```bash
# Roll back deployment
kubectl rollout undo deployment/<name> -n <namespace>
kubectl rollout status deployment/<name> -n <namespace>

# Roll back Helm release
helm rollback <release> <previous-revision> -n <namespace>
```

---

## Audit of Rollback Events

All rollback initiations are logged to the immutable audit chain:

```bash
# Retrieve rollback audit events for a correlation ID
curl -H "Authorization: Bearer $AUDITOR_TOKEN" \
  "http://localhost:8003/v1/audit/events/{correlation_id}/chain" \
  | jq '[.[] | select(.event_type == "ROLLBACK_INITIATED" or .event_type == "ROLLBACK_COMPLETED")]'
```

---

## Post-Rollback Checklist

- [ ] Verify target resource is in pre-operation state
- [ ] Run domain validation steps from `rollback_validation_steps`
- [ ] Update change request (ITSM) with rollback outcome
- [ ] Create incident record if rollback was unplanned
- [ ] Notify SOC per EAAP-OPS-001 escalation path if blast radius was DOMAIN or higher
- [ ] Review audit chain integrity: call `/v1/audit/events/{correlation_id}/verify`
