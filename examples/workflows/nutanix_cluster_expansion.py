"""
EAAP Control Plane - First Deterministic Orchestration Workflow Example

Scenario: Nutanix Cluster Expansion Assessment
  - Assess impact of adding 3 new nodes to a Nutanix HCI cluster
  - Demonstrates full EAAP-ARCH-003 decision flow
  - Shows evidence classification, confidence gating, governance evaluation
  - Produces Plan-Approve-Execute-Audit output

This example runs inline (no external services required for Phase 1).
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

# Add project paths
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "shared" / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "governance" / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "agents" / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "orchestrator" / "src"))

from eaap_shared.enums import DomainType
from eaap_shared.models import OrchestrationRequest
from eaap_orchestrator.pipelines.orchestration_pipeline import OrchestrationPipeline


async def run_workflow() -> None:
    """Execute the Nutanix cluster expansion assessment workflow."""

    print("=" * 70)
    print("EAAP Control Plane - Orchestration Workflow Example")
    print("Scenario: Nutanix Cluster Expansion Assessment")
    print("=" * 70)
    print()

    # ── Step 1: Build Orchestration Request ──────────────────────────────
    request = OrchestrationRequest(
        submitted_by="john.smith@enterprise.com",
        tenant_id="tenant-production-001",
        intent=(
            "Assess the operational impact and approval requirements for adding "
            "3 new Nutanix nodes to cluster CLUSTER-HQ-01. The cluster is currently "
            "at 78% storage utilisation. This is a planned capacity expansion."
        ),
        context={
            "accountability_d2_owner": "platform-operations-team",
            "environment": "production",
            "cluster_id": "CLUSTER-HQ-01",
            "current_storage_utilisation": "78%",
            "planned_node_model": "NX-3170-G8",
            "maintenance_window": "Saturday 02:00-06:00 UTC",
        },
        requested_domains=[DomainType.NUTANIX],
        urgency="Medium",
        change_request_id="CHG0012345",
    )

    print(f"Request ID:      {request.request_id}")
    print(f"Correlation ID:  {request.correlation_id}")
    print(f"Submitted by:    {request.submitted_by}")
    print(f"Tenant:          {request.tenant_id}")
    print(f"Intent:          {request.intent[:80]}...")
    print(f"Change Request:  {request.change_request_id}")
    print()

    # ── Step 2: Execute Orchestration Pipeline ────────────────────────────
    print("Running EAAP-ARCH-003 decision pipeline...")
    print()

    pipeline = OrchestrationPipeline()
    response = await pipeline.execute(request)

    # ── Step 3: Display Results ───────────────────────────────────────────
    print("=" * 70)
    print("ORCHESTRATION RESULT")
    print("=" * 70)
    print()

    print(f"Decision:           {response.decision.value}")
    print(f"Governance Verdict: {response.governance.verdict.value}")
    print(f"Confidence:         {response.aggregate_confidence:.3f}")
    print(f"Approval Required:  {response.required_approval_tier.value}")
    print(f"Conflicts:          {len(response.conflicts_detected)} detected, "
          f"{'all resolved' if response.conflicts_resolved else 'UNRESOLVED'}")
    print()

    print("-" * 70)
    print("GOVERNING RULES EVALUATION (GR-001 to GR-011)")
    print("-" * 70)
    for eval_result in response.governance.rule_evaluations:
        status_icon = {
            "PASS": "[PASS]",
            "FAIL": "[FAIL]",
            "WARNING": "[WARN]",
            "NOT_APPLICABLE": "[N/A ]",
        }.get(eval_result.result.value, "[?   ]")
        print(f"  {status_icon} {eval_result.rule.value}: {eval_result.result.value}")
        print(f"    {eval_result.rationale[:110]}")
        print()

    if response.governance.blocking_rules:
        print("BLOCKING VIOLATIONS:")
        for rule in response.governance.blocking_rules:
            print(f"  [FAIL] {rule.value}")
        print()

    if response.governance.warnings:
        print("WARNINGS:")
        for warning in response.governance.warnings:
            print(f"  [WARN] {warning[:120]}")
        print()

    print("-" * 70)
    print("DOMAIN RECOMMENDATIONS")
    print("-" * 70)
    for rec in response.domain_recommendations:
        print(f"\nDomain: {rec.domain.value.upper()}")
        print(f"Confidence: {rec.confidence_score:.3f}")
        print(f"Blast Radius: {rec.blast_radius.value}")
        print(f"Approval Tier: {rec.required_approval_tier.value}")
        print(f"Evidence (lowest class): {rec.evidence.lowest_class.value}")
        print(f"Evidence items: {len(rec.evidence.items)}")
        print(f"\nRecommendation:\n{rec.recommendation[:500]}")
        print()

        if rec.rollback_steps:
            print("Rollback Steps:")
            for step in rec.rollback_steps:
                print(f"  {step}")
        print()

    print("-" * 70)
    print("AUTHORITATIVE RECOMMENDATION")
    print("-" * 70)
    print(response.recommendation)
    print()

    print("-" * 70)
    print("RATIONALE")
    print("-" * 70)
    print(response.rationale)
    print()

    # ── CAB Integration ───────────────────────────────────────────────────
    if response.cab_integration_payload:
        print("-" * 70)
        print("CAB INTEGRATION PAYLOAD")
        print("-" * 70)
        print(json.dumps(response.cab_integration_payload, indent=2))
        print()

    # ── Execution Token ───────────────────────────────────────────────────
    if response.execution_token:
        token = response.execution_token
        print("-" * 70)
        print("EXECUTION TOKEN (T0 - Automated Path)")
        print("-" * 70)
        print(f"Token ID:        {token.token_id}")
        print(f"State:           {token.state.value}")
        print(f"Expires:         {token.expires_at.isoformat()}")
        print(f"Allowed actions: {token.allowed_actions}")
        print(f"Rollback plan:   {token.rollback_plan_id}")
        print()
    else:
        print("-" * 70)
        print(f"APPROVAL / RESOLUTION REQUIRED: {response.required_approval_tier.value}")
        print(f"Governance verdict:              {response.governance.verdict.value}")
        if response.governance.blocking_rules:
            print("Blocking rules to resolve:")
            for rule in response.governance.blocking_rules:
                ev = next(
                    e for e in response.governance.rule_evaluations if e.rule == rule
                )
                print(f"  {rule.value}: {ev.rationale[:110]}")
        if response.summary_for_approver:
            print("-" * 70)
            print("APPROVER SUMMARY")
            print(response.summary_for_approver)
        print()

    print("=" * 70)
    print("Workflow complete. Correlation ID:", response.correlation_id)
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(run_workflow())
