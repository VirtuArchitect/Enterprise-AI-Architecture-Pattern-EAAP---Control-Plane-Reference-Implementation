# RB-002: Approval Escalation and Stale Approval Management

**Document ID:** EAAP-CP-RB-002  
**Version:** 1.0  
**Date:** 2026-05-16  

---

## Overview

Approval requests expire automatically if not decided within their tier window.
This runbook covers escalation procedures, stale approval cleanup, and emergency override paths.

---

## Approval Tier Windows

| Tier | Window | Required Approvers | Escalation Path |
|------|--------|--------------------|----------------|
| T0 | Automated | 0 | N/A |
| T1 | 24 hours | 1 | Escalate to T2 approvers |
| T2 | 48 hours | 2 (different teams) | Escalate to T3 |
| T3 | 72 hours | 3 (senior leadership) | CAB emergency review |

---

## Viewing Pending Approvals

```bash
# Via API
curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:8004/v1/approvals/?tier=T2

# Via UI
http://localhost:3000/approvals
```

---

## Manually Expiring Stale Approvals

```bash
# Trigger stale expiry (scheduled job, but can run manually)
curl -X POST -H "Authorization: Bearer $ADMIN_TOKEN" \
  http://localhost:8004/v1/approvals/admin/expire-stale
```

---

## Conditional Override Escalation (Low Confidence)

When `conditional_override_applicable=true` in a governance decision:
1. The request has confidence between 0.40 and 0.85
2. ESCALATE verdict is issued; approval tier is elevated
3. Approver summary explicitly states "Conditional Override active"
4. Approvers must review the confidence score and evidence class before deciding
5. Approve only if compensating controls or additional evidence are confirmed

**Approvers must NOT approve Conditional Override requests without explicit review of evidence classification.**

---

## Emergency Revocation of Execution Token

If a situation changes after token issuance:

```bash
curl -X POST \
  -H "Authorization: Bearer $SECURITY_ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"reason": "Emergency revocation - environment state changed"}' \
  http://localhost:8002/v1/execute/tokens/{token_id}/revoke
```

The revocation is recorded in the audit chain (GR-008).

---

## CAB Integration (ServiceNow/Jira)

When `change_request_id` is present in a request:
1. EAAP automatically pushes governance verdict to the change request
2. CAB reviewers see EAAP confidence score, tier, and GR evaluation summary
3. CAB approval does NOT substitute for EAAP T3 approval — both are required
4. EAAP T3 approval and CAB approval are independent parallel gates
