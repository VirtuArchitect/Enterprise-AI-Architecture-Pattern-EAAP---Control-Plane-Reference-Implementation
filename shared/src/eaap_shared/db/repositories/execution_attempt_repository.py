"""Repository for durable execution idempotency attempts."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from eaap_shared.logging import get_logger

logger = get_logger(__name__)


class ExecutionAttemptRepository:
    """Durably records gateway idempotency keys and cached execution results."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_existing_attempt(self, idempotency_key: str) -> Optional[dict[str, Any]]:
        existing = await self._session.execute(
            text("""
                SELECT state, result, error
                FROM execution_attempts
                WHERE idempotency_key = :idempotency_key
            """),
            {"idempotency_key": idempotency_key},
        )
        row = existing.fetchone()
        if not row:
            return None
        result_payload = row[1]
        if isinstance(result_payload, str):
            result_payload = json.loads(result_payload)
        return {
            "status": "DUPLICATE_REQUEST_SUPPRESSED",
            "state": row[0],
            "result": result_payload,
            "error": row[2],
        }

    async def begin_attempt(
        self,
        idempotency_key: str,
        token_id: str,
        action: str,
        tenant_id: str,
        actor: str,
    ) -> Optional[dict[str, Any]]:
        """Create an attempt row.

        Returns an existing result envelope when the idempotency key was already seen.
        """
        result = await self._session.execute(
            text("""
                INSERT INTO execution_attempts
                    (idempotency_key, token_id, action, tenant_id, actor, state)
                VALUES
                    (:idempotency_key, :token_id, :action, :tenant_id, :actor, 'STARTED')
                ON CONFLICT (idempotency_key) DO NOTHING
                RETURNING idempotency_key
            """),
            {
                "idempotency_key": idempotency_key,
                "token_id": token_id,
                "action": action,
                "tenant_id": tenant_id,
                "actor": actor,
            },
        )
        inserted = result.fetchone()
        await self._session.commit()
        if inserted:
            return None

        return await self.get_existing_attempt(idempotency_key) or {
            "status": "DUPLICATE_REQUEST_SUPPRESSED",
            "state": "UNKNOWN",
            "result": None,
            "error": None,
        }

    async def complete_attempt(self, idempotency_key: str, result: dict[str, Any]) -> None:
        await self._session.execute(
            text("""
                UPDATE execution_attempts
                SET state = 'COMPLETED',
                    result = :result,
                    completed_at = :completed_at
                WHERE idempotency_key = :idempotency_key
            """),
            {
                "idempotency_key": idempotency_key,
                "result": json.dumps(result),
                "completed_at": datetime.now(timezone.utc),
            },
        )
        await self._session.commit()

    async def fail_attempt(self, idempotency_key: str, error: str) -> None:
        await self._session.execute(
            text("""
                UPDATE execution_attempts
                SET state = 'FAILED',
                    error = :error,
                    completed_at = :completed_at
                WHERE idempotency_key = :idempotency_key
            """),
            {
                "idempotency_key": idempotency_key,
                "error": error,
                "completed_at": datetime.now(timezone.utc),
            },
        )
        await self._session.commit()
