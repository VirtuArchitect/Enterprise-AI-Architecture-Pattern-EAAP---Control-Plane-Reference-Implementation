# Use Cases

Tags: #eaap #use-cases

## 1. Backup Restore Automation Assessment

Question:

```text
Can this backup restore be automated, or does it need human approval?
```

Domains:

- Commvault
- Storage
- Windows/RHEL
- Database

Outcome:

- Determine evidence quality.
- Assess blast radius.
- Require T1/T2/T3 approval if data integrity, production impact, or cross-domain dependency exists.
- Generate a governed recommendation and rollback expectations.

## 2. Nutanix Cluster Expansion

Question:

```text
Can we add nodes to a Nutanix cluster during the maintenance window?
```

Domains:

- Nutanix
- Network
- Storage
- Automation

Outcome:

- Capacity and risk recommendation.
- Evidence-backed preconditions.
- Rollback plan.
- CAB payload if linked to a change request.

## 3. VMware Maintenance Change

Question:

```text
Can ESXi hosts be patched in production this weekend?
```

Domains:

- VMware
- Network
- Storage
- Security

Outcome:

- Conservative blast-radius scoring.
- Approval tier assignment.
- ServiceNow write-back to the change request.

## 4. Network Firewall or ACL Change

Question:

```text
Can an ACL be updated to support an application migration?
```

Domains:

- Network
- Security
- Application/Database if relevant

Outcome:

- Detect cross-domain impact.
- Escalate if connectivity or security posture risk is high.
- Record evidence and audit trail.

## 5. Kubernetes Platform Change

Question:

```text
Can this deployment strategy be automated for a production cluster?
```

Domains:

- Kubernetes
- Security
- Automation
- Network

Outcome:

- Evaluate rollback and readiness.
- Block or escalate if rollback is missing.
- Route to approval before execution.

## 6. Multi-Domain Recommendation Consolidation

Question:

```text
Ask multiple domain agents for recommendations, then consolidate into one governed answer.
```

Flow:

1. Orchestrator classifies intent and selects domains.
2. Domain registry fans out requests to agents.
3. Agents return recommendations.
4. Evidence Engine enriches results.
5. Governance and Policy engines evaluate.
6. Conflicts are resolved conservatively.
7. One authoritative answer is returned.

