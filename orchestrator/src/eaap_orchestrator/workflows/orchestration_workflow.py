"""Temporal Workflow - Durable EAAP orchestration with automatic retry and state.

Temporal provides durable execution for the EAAP orchestration pipeline.
The workflow state persists across restarts, enabling multi-day approval
workflows without losing context.

Usage:
    worker = await start_temporal_worker()
    result = await execute_workflow(request)
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Optional

from eaap_shared.enums import ApprovalTier, GovernanceVerdict
from eaap_shared.logging import get_logger
from eaap_shared.models import OrchestrationRequest, OrchestrationResponse

logger = get_logger(__name__)

TEMPORAL_HOST = "temporal:7233"
TEMPORAL_NAMESPACE = "eaap"
TASK_QUEUE = "eaap-orchestration"


# ── Temporal Activities ───────────────────────────────────────────────────

async def classify_intent_activity(request_json: str) -> list:
    """Temporal activity: classify intent and return domain list."""
    import json
    from eaap_orchestrator.pipelines.orchestration_pipeline import OrchestrationPipeline
    request = OrchestrationRequest.model_validate_json(request_json)
    pipeline = OrchestrationPipeline()
    domains = pipeline._classify_intent(request)
    return [d.value for d in domains]


async def delegate_domains_activity(request_json: str, domain_values: list) -> list:
    """Temporal activity: delegate to domain agents and return recommendations."""
    import json
    from eaap_shared.enums import DomainType
    from eaap_orchestrator.pipelines.orchestration_pipeline import OrchestrationPipeline
    request = OrchestrationRequest.model_validate_json(request_json)
    domains = [DomainType(d) for d in domain_values]
    pipeline = OrchestrationPipeline()
    recs = await pipeline._delegate_to_domains(request, domains)
    return [r.model_dump_json() for r in recs]


async def evaluate_governance_activity(request_json: str, recs_json: list) -> str:
    """Temporal activity: run governance engine and return decision JSON."""
    from eaap_shared.models import DomainRecommendation
    from eaap_governance.engine import GovernanceEngine
    request = OrchestrationRequest.model_validate_json(request_json)
    recs = [DomainRecommendation.model_validate_json(r) for r in recs_json]
    engine = GovernanceEngine()
    decision = engine.evaluate(request, recs)
    return decision.model_dump_json()


async def wait_for_approval_activity(approval_id: str, timeout_seconds: int) -> str:
    """Temporal activity: poll for approval decision with timeout."""
    from eaap_approval.workflow import _pending_approvals
    from eaap_shared.enums import ExecutionState
    import asyncio

    deadline = asyncio.get_event_loop().time() + timeout_seconds
    while asyncio.get_event_loop().time() < deadline:
        approval = _pending_approvals.get(approval_id)
        if approval and approval.state in (ExecutionState.APPROVED, ExecutionState.REJECTED):
            return approval.state.value
        await asyncio.sleep(30)  # poll every 30s
    return ExecutionState.EXPIRED.value


# ── Temporal Workflow ─────────────────────────────────────────────────────

class EAAPOrchestrationWorkflow:
    """Durable EAAP orchestration workflow.

    Handles the full PLAN-APPROVE-EXECUTE-AUDIT lifecycle with Temporal's
    durable execution guarantee. Approval waits can span hours or days
    without losing workflow state.
    """

    async def run(self, request_json: str) -> str:
        """Execute the full EAAP orchestration workflow."""
        try:
            from temporalio import workflow, activity
            from temporalio.common import RetryPolicy

            retry = RetryPolicy(
                maximum_attempts=3,
                initial_interval=timedelta(seconds=5),
                maximum_interval=timedelta(minutes=1),
            )

            # Step 1: Intent classification
            domain_values = await workflow.execute_activity(
                classify_intent_activity,
                request_json,
                start_to_close_timeout=timedelta(seconds=30),
                retry_policy=retry,
            )

            # Step 2: Domain delegation
            recs_json = await workflow.execute_activity(
                delegate_domains_activity,
                args=[request_json, domain_values],
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=retry,
            )

            # Step 3: Governance evaluation
            decision_json = await workflow.execute_activity(
                evaluate_governance_activity,
                args=[request_json, recs_json],
                start_to_close_timeout=timedelta(seconds=30),
                retry_policy=retry,
            )

            from eaap_shared.models import GovernanceDecision
            decision = GovernanceDecision.model_validate_json(decision_json)

            # Step 4: Approval wait (if needed)
            if decision.verdict != GovernanceVerdict.BLOCK:
                if decision.required_approval_tier != ApprovalTier.TIER_0:
                    tier_timeouts = {
                        ApprovalTier.TIER_1: 86400,   # 24h
                        ApprovalTier.TIER_2: 172800,  # 48h
                        ApprovalTier.TIER_3: 259200,  # 72h
                    }
                    timeout = tier_timeouts.get(decision.required_approval_tier, 86400)
                    approval_id = workflow.info().workflow_id + "-approval"
                    approval_state = await workflow.execute_activity(
                        wait_for_approval_activity,
                        args=[approval_id, timeout],
                        start_to_close_timeout=timedelta(seconds=timeout + 60),
                        retry_policy=RetryPolicy(maximum_attempts=1),
                    )
                    logger.info("Approval outcome", state=approval_state)

            return decision_json

        except ImportError:
            # Temporal not installed - fall back to direct pipeline execution
            from eaap_orchestrator.pipelines.orchestration_pipeline import OrchestrationPipeline
            request = OrchestrationRequest.model_validate_json(request_json)
            pipeline = OrchestrationPipeline()
            response = await pipeline.execute(request)
            return response.model_dump_json()


async def start_temporal_worker() -> None:
    """Start the Temporal worker. Called at service startup."""
    try:
        from temporalio.client import Client
        from temporalio.worker import Worker

        client = await Client.connect(TEMPORAL_HOST, namespace=TEMPORAL_NAMESPACE)
        worker = Worker(
            client,
            task_queue=TASK_QUEUE,
            workflows=[EAAPOrchestrationWorkflow],
            activities=[
                classify_intent_activity,
                delegate_domains_activity,
                evaluate_governance_activity,
                wait_for_approval_activity,
            ],
        )
        logger.info("Temporal worker started", host=TEMPORAL_HOST, namespace=TEMPORAL_NAMESPACE)
        await worker.run()
    except ImportError:
        logger.info("Temporal not installed - running without durable workflows")
    except Exception as exc:
        logger.warning("Temporal unavailable - running without durable workflows", error=str(exc))
