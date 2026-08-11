"""Repository for execution tokens and rollback plans."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from eaap_shared.enums import ExecutionState
from eaap_shared.logging import get_logger
from eaap_shared.models import ExecutionToken, RollbackPlan

logger = get_logger(__name__)


class TokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save_token(self, token: ExecutionToken) -> None:
        await self._session.execute(
            text("""
                INSERT INTO execution_tokens
                    (token_id, correlation_id, issued_at, expires_at, state,
                     tenant_id, authorized_actor, target_domain, blast_radius, rollback_plan_id,
                     allowed_actions, approved_by, idempotency_key, issued_for_approval_id, full_token)
                VALUES
                    (:token_id, :correlation_id, :issued_at, :expires_at, :state,
                     :tenant_id, :authorized_actor, :target_domain, :blast_radius, :rollback_plan_id,
                     :allowed_actions, :approved_by, :idempotency_key, :issued_for_approval_id, :full_token)
                ON CONFLICT (token_id) DO UPDATE SET
                    state = EXCLUDED.state,
                    full_token = EXCLUDED.full_token
            """),
            {
                "token_id": token.token_id,
                "correlation_id": token.correlation_id,
                "issued_at": token.issued_at,
                "expires_at": token.expires_at,
                "state": token.state.value,
                "tenant_id": token.tenant_id,
                "authorized_actor": token.authorized_actor,
                "target_domain": token.target_domain.value,
                "blast_radius": token.blast_radius.value,
                "rollback_plan_id": token.rollback_plan_id,
                "allowed_actions": token.allowed_actions,
                "approved_by": token.approved_by,
                "idempotency_key": str(token.idempotency_key),
                "issued_for_approval_id": token.issued_for_approval_id,
                "full_token": token.model_dump_json(),
            },
        )
        await self._session.commit()

    async def update_state(
        self,
        token_id: str,
        state: ExecutionState,
        actor: str,
        reason: Optional[str] = None,
    ) -> None:
        now = datetime.now(timezone.utc)
        if state == ExecutionState.REVOKED:
            await self._session.execute(
                text("""
                    UPDATE execution_tokens
                    SET state = :state,
                        full_token = jsonb_set(full_token, '{state}', to_jsonb(CAST(:state_json AS text))),
                        revocation_reason = :reason,
                        revoked_at = :now
                    WHERE token_id = :token_id
                """),
                {
                    "state": state.value,
                    "state_json": state.value,
                    "reason": reason,
                    "now": now,
                    "token_id": token_id,
                },
            )
        else:
            await self._session.execute(
                text("""
                    UPDATE execution_tokens
                    SET state = :state,
                        full_token = jsonb_set(full_token, '{state}', to_jsonb(CAST(:state_json AS text)))
                    WHERE token_id = :token_id
                """),
                {"state": state.value, "state_json": state.value, "token_id": token_id},
            )
        await self._session.commit()
        logger.info("Token state updated", token_id=token_id, state=state.value)

    async def get_token(self, token_id: str) -> Optional[ExecutionToken]:
        result = await self._session.execute(
            text("SELECT full_token FROM execution_tokens WHERE token_id = :id"),
            {"id": token_id},
        )
        row = result.fetchone()
        if not row:
            return None
        return (
            ExecutionToken.model_validate(row[0])
            if isinstance(row[0], dict)
            else ExecutionToken.model_validate_json(row[0])
        )

    async def get_by_correlation(self, correlation_id: str) -> List[ExecutionToken]:
        result = await self._session.execute(
            text("""
                SELECT full_token FROM execution_tokens
                WHERE correlation_id = :correlation_id
                ORDER BY issued_at DESC
            """),
            {"correlation_id": correlation_id},
        )
        return [
            ExecutionToken.model_validate(row[0])
            if isinstance(row[0], dict)
            else ExecutionToken.model_validate_json(row[0])
            for row in result.fetchall()
        ]

    async def save_rollback_plan(self, plan: RollbackPlan) -> None:
        await self._session.execute(
            text("""
                INSERT INTO rollback_plans
                    (plan_id, correlation_id, created_by, target_domain, rollback_steps, full_plan)
                VALUES
                    (:plan_id, :correlation_id, :created_by, :target_domain, :rollback_steps, :full_plan)
                ON CONFLICT (plan_id) DO UPDATE SET
                    full_plan = EXCLUDED.full_plan
            """),
            {
                "plan_id": plan.plan_id,
                "correlation_id": plan.correlation_id,
                "created_by": plan.created_by,
                "target_domain": plan.target_domain.value,
                "rollback_steps": plan.rollback_steps,
                "full_plan": plan.model_dump_json(),
            },
        )
        await self._session.commit()

    async def get_rollback_plan(self, plan_id: str) -> Optional[RollbackPlan]:
        result = await self._session.execute(
            text("SELECT full_plan FROM rollback_plans WHERE plan_id = :id"),
            {"id": plan_id},
        )
        row = result.fetchone()
        if not row:
            return None
        return (
            RollbackPlan.model_validate(row[0])
            if isinstance(row[0], dict)
            else RollbackPlan.model_validate_json(row[0])
        )
