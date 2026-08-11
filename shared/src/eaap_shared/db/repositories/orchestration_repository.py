"""Repository for orchestration requests and responses."""

from __future__ import annotations

import json
from typing import Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from eaap_shared.logging import get_logger
from eaap_shared.models import OrchestrationRequest, OrchestrationResponse

logger = get_logger(__name__)


class OrchestrationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save_request(self, request: OrchestrationRequest) -> None:
        await self._session.execute(
            text("""
                INSERT INTO orchestration_requests
                    (request_id, correlation_id, tenant_id, submitted_by,
                     submitted_at, intent, context, change_request_id)
                VALUES
                    (:request_id, :correlation_id, :tenant_id, :submitted_by,
                     :submitted_at, :intent, :context, :change_request_id)
                ON CONFLICT (correlation_id) DO NOTHING
            """),
            {
                "request_id": request.request_id,
                "correlation_id": request.correlation_id,
                "tenant_id": request.tenant_id,
                "submitted_by": request.submitted_by,
                "submitted_at": request.submitted_at,
                "intent": request.intent,
                "context": json.dumps(request.context),
                "change_request_id": request.change_request_id,
            },
        )
        await self._session.commit()

    async def save_response(self, response: OrchestrationResponse) -> None:
        await self._session.execute(
            text("""
                INSERT INTO orchestration_responses
                    (response_id, correlation_id, request_id, generated_at,
                     decision, governance_verdict, aggregate_confidence,
                     required_approval_tier, recommendation, rationale, full_response)
                VALUES
                    (:response_id, :correlation_id, :request_id, :generated_at,
                     :decision, :governance_verdict, :aggregate_confidence,
                     :required_approval_tier, :recommendation, :rationale, :full_response)
            """),
            {
                "response_id": response.response_id,
                "correlation_id": response.correlation_id,
                "request_id": response.request_id,
                "generated_at": response.generated_at,
                "decision": response.decision.value,
                "governance_verdict": response.governance.verdict.value,
                "aggregate_confidence": response.aggregate_confidence,
                "required_approval_tier": response.required_approval_tier.value,
                "recommendation": response.recommendation,
                "rationale": response.rationale,
                "full_response": response.model_dump_json(),
            },
        )
        await self._session.commit()

    async def get_response(
        self, correlation_id: str, tenant_id: Optional[str] = None
    ) -> Optional[OrchestrationResponse]:
        query = """
            SELECT full_response FROM orchestration_responses r
            JOIN orchestration_requests q ON r.correlation_id = q.correlation_id
            WHERE r.correlation_id = :correlation_id
        """
        params: dict = {"correlation_id": correlation_id}
        if tenant_id:
            query += " AND q.tenant_id = :tenant_id"
            params["tenant_id"] = tenant_id

        result = await self._session.execute(text(query), params)
        row = result.fetchone()
        if not row:
            return None
        return (
            OrchestrationResponse.model_validate(row[0])
            if isinstance(row[0], dict)
            else OrchestrationResponse.model_validate_json(row[0])
        )
