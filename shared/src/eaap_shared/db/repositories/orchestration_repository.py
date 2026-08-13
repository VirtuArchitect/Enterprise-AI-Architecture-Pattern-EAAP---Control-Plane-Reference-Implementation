"""Repository for orchestration requests and responses."""

from __future__ import annotations

import json
from typing import List, Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from eaap_shared.logging import get_logger
from eaap_shared.models import (
    OrchestrationHistoryItem,
    OrchestrationRequest,
    OrchestrationResponse,
)

logger = get_logger(__name__)


def _response_from_payload(payload: object) -> OrchestrationResponse:
    if isinstance(payload, str):
        return OrchestrationResponse.model_validate_json(payload)
    return OrchestrationResponse.model_validate(payload)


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
                     :submitted_at, :intent, CAST(:context AS jsonb), :change_request_id)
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
                     :required_approval_tier, :recommendation, :rationale,
                     CAST(:full_response AS jsonb))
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

    async def get_request(self, correlation_id: str) -> Optional[OrchestrationRequest]:
        result = await self._session.execute(
            text("""
                SELECT request_id, correlation_id, submitted_at, submitted_by,
                       tenant_id, intent, context, change_request_id
                FROM orchestration_requests
                WHERE correlation_id = :correlation_id
                ORDER BY submitted_at DESC
                LIMIT 1
            """),
            {"correlation_id": correlation_id},
        )
        row = result.fetchone()
        if not row:
            return None
        return OrchestrationRequest(
            request_id=str(row.request_id),
            correlation_id=str(row.correlation_id),
            submitted_at=row.submitted_at,
            submitted_by=row.submitted_by,
            tenant_id=row.tenant_id,
            intent=row.intent,
            context=row.context if isinstance(row.context, dict) else json.loads(row.context or "{}"),
            change_request_id=row.change_request_id,
        )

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
        query += " ORDER BY r.generated_at DESC LIMIT 1"

        result = await self._session.execute(text(query), params)
        row = result.fetchone()
        if not row:
            return None
        return _response_from_payload(row[0])

    async def search(
        self,
        tenant_id: str,
        query_text: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[OrchestrationHistoryItem]:
        query = """
            SELECT DISTINCT ON (q.correlation_id)
                q.correlation_id,
                q.request_id,
                q.submitted_at,
                q.submitted_by,
                q.tenant_id,
                q.intent,
                q.change_request_id,
                r.generated_at,
                r.decision,
                r.governance_verdict,
                r.aggregate_confidence,
                r.required_approval_tier
            FROM orchestration_requests q
            LEFT JOIN orchestration_responses r ON r.correlation_id = q.correlation_id
            WHERE q.tenant_id = :tenant_id
        """
        params: dict = {
            "tenant_id": tenant_id,
            "limit": min(max(limit, 1), 100),
            "offset": max(offset, 0),
        }
        if query_text:
            query += """
                AND (
                    q.correlation_id::text ILIKE :q OR
                    q.request_id::text ILIKE :q OR
                    q.submitted_by ILIKE :q OR
                    q.intent ILIKE :q OR
                    COALESCE(q.change_request_id, '') ILIKE :q OR
                    COALESCE(r.decision, '') ILIKE :q OR
                    COALESCE(r.governance_verdict, '') ILIKE :q
                )
            """
            params["q"] = f"%{query_text}%"

        query += """
            ORDER BY q.correlation_id, r.generated_at DESC NULLS LAST, q.submitted_at DESC
            LIMIT :limit OFFSET :offset
        """

        result = await self._session.execute(text(query), params)
        return [
            OrchestrationHistoryItem(
                correlation_id=str(row.correlation_id),
                request_id=str(row.request_id),
                submitted_at=row.submitted_at,
                submitted_by=row.submitted_by,
                tenant_id=row.tenant_id,
                intent=row.intent,
                change_request_id=row.change_request_id,
                generated_at=row.generated_at,
                decision=row.decision,
                governance_verdict=row.governance_verdict,
                aggregate_confidence=float(row.aggregate_confidence)
                if row.aggregate_confidence is not None
                else None,
                required_approval_tier=row.required_approval_tier,
            )
            for row in result.fetchall()
        ]
