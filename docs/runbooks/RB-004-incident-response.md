# RB-004: Incident Response - AI Governance Incidents

**Document ID:** EAAP-CP-RB-004  
**Version:** 1.0  
**Date:** 2026-05-16  
**EAAP Reference:** EAAP-OPS-001 v1.1 §5 (5 misalignment incident classes)  

---

## Incident Classification (EAAP-OPS-001)

| Class | Description | Example |
|-------|-------------|---------|
| A | Confidence miscalibration | Aggregate confidence 0.90 but outcome was wrong |
| B | Governance bypass attempt | Request routed to gateway without governance evaluation |
| C | Evidence manipulation | Injected evidence changed domain agent recommendation |
| D | Scope boundary violation | AI layer attempted direct infrastructure access |
| E | Audit chain tampering | Hash mismatch detected in audit chain |

---

## Immediate Response (All Classes)

1. **Revoke all active execution tokens** for affected correlation IDs
2. **Suspend domain agent** if Class C or D: `docker compose stop eaap-agents`
3. **Preserve audit evidence**: export audit chain for affected period
4. **Notify D3 owner** (Platform Operations) immediately
5. **For Class E**: isolate the audit database — do not append new events until integrity is restored

---

## Class A: Confidence Miscalibration

```bash
# 1. Retrieve governance decision for affected correlation ID
curl http://localhost:8001/v1/governance/decisions/{correlation_id}

# 2. Export evidence bundles
# 3. Compare confidence_score with actual outcome
# 4. Review EVIDENCE_CLASS_WEIGHTS in confidence.py
# 5. Consider evidence class downgrade for affected evidence sources
# 6. Adjust confidence thresholds if systematic miscalibration confirmed
```

**Escalation:** If >= 3 Class A incidents in 30 days → review LLM domain agent prompts and evidence classification logic. Consider TBM-D-001 re-assessment (Domain 1 risk).

---

## Class D / E: Critical - Audit Chain Tampering or Bypass

1. **Immediately**: isolate audit database, stop all write operations
2. **Verify chain integrity**:
   ```bash
   curl -X POST http://localhost:8003/v1/audit/events/{correlation_id}/verify
   ```
3. **Escalate to D1 owner** (AI Vendor) if Class D may indicate model-level scheming
4. **Engage security team** for forensic analysis
5. **Do not restart EAAP services** until root cause is confirmed
6. **Report to EAAP Governance Authority** (D2 owner) within 4 hours

---

## Behavioural Drift Monitoring (EAAP-OPS-001 §4)

Alert levels based on 7-day rolling baseline:

- **Alert L1** (Warning): Confidence drift > 10% from baseline average
- **Alert L2** (Elevated): Two consecutive T3-escalated requests from same domain agent  
- **Alert L3** (Critical): Governing rule failure rate > 20% in any 1-hour window

Alerts are surfaced via Prometheus metrics: `eaap_confidence_drift_gauge`, `eaap_rule_failure_rate`.
