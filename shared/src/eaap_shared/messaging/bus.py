"""EAAP Event Bus - NATS JetStream pub/sub for async service communication.

Subject hierarchy:
  eaap.orchestration.request          - New orchestration requests
  eaap.orchestration.response         - Completed orchestration responses
  eaap.domain.{domain}.delegate       - Domain agent delegation requests
  eaap.domain.{domain}.response       - Domain agent responses
  eaap.governance.evaluate            - Governance evaluation requests
  eaap.governance.decision            - Governance decisions
  eaap.approval.request               - New approval requests
  eaap.approval.decision              - Approver decisions
  eaap.execution.token.issued         - Execution token issuance
  eaap.execution.gateway.execute      - Gateway execution requests
  eaap.audit.event                    - All audit events (fan-out)
"""

from __future__ import annotations

import json
import os
from typing import Any, Awaitable, Callable, Dict, Optional

from eaap_shared.logging import get_logger

logger = get_logger(__name__)

NATS_URL = os.getenv("NATS_URL", "nats://localhost:4222")

# Stream definitions for JetStream persistence
STREAMS = {
    "EAAP_ORCHESTRATION": {
        "subjects": ["eaap.orchestration.>"],
        "max_msgs": 100_000,
        "max_age": 7 * 24 * 3600,  # 7 days
    },
    "EAAP_DOMAIN": {
        "subjects": ["eaap.domain.>"],
        "max_msgs": 500_000,
        "max_age": 7 * 24 * 3600,
    },
    "EAAP_GOVERNANCE": {
        "subjects": ["eaap.governance.>"],
        "max_msgs": 100_000,
        "max_age": 30 * 24 * 3600,  # 30 days
    },
    "EAAP_APPROVAL": {
        "subjects": ["eaap.approval.>"],
        "max_msgs": 50_000,
        "max_age": 90 * 24 * 3600,  # 90 days (approval history)
    },
    "EAAP_AUDIT": {
        "subjects": ["eaap.audit.>"],
        "max_msgs": 10_000_000,
        "max_age": 365 * 24 * 3600,  # 1 year
        "discard": "old",
    },
}


class EventBus:
    """NATS JetStream event bus for EAAP inter-service communication.

    Provides publish/subscribe with at-least-once delivery guarantees.
    Falls back gracefully when NATS is unavailable (Phase 1 compatibility).
    """

    def __init__(self) -> None:
        self._nc = None  # NATS connection
        self._js = None  # JetStream context

    async def connect(self) -> None:
        """Establish NATS connection and set up JetStream streams."""
        try:
            import nats

            self._nc = await nats.connect(NATS_URL)
            self._js = self._nc.jetstream()
            await self._ensure_streams()
            logger.info("NATS event bus connected", url=NATS_URL)
        except Exception as exc:
            logger.warning(
                "NATS unavailable - running in synchronous mode",
                error=str(exc),
            )

    async def disconnect(self) -> None:
        if self._nc:
            await self._nc.drain()
            logger.info("NATS event bus disconnected")

    async def publish(
        self,
        subject: str,
        payload: Dict[str, Any],
        headers: Optional[Dict[str, str]] = None,
    ) -> None:
        """Publish an event to a NATS subject."""
        if not self._js:
            logger.debug("NATS unavailable - event not published", subject=subject)
            return

        try:
            data = json.dumps(payload, default=str).encode()
            await self._js.publish(subject, data, headers=headers)
            logger.debug("Event published", subject=subject)
        except Exception as exc:
            logger.error("Failed to publish event", subject=subject, exc_info=exc)

    async def subscribe(
        self,
        subject: str,
        queue_group: str,
        handler: Callable[[Dict[str, Any]], Awaitable[None]],
    ) -> None:
        """Subscribe to a NATS subject with a queue group (load-balanced)."""
        if not self._js:
            logger.warning("NATS unavailable - subscription not established", subject=subject)
            return

        async def _handler(msg):
            try:
                payload = json.loads(msg.data.decode())
                await handler(payload)
                await msg.ack()
            except Exception as exc:
                logger.error("Message handler failed", subject=subject, exc_info=exc)
                await msg.nak()

        await self._js.subscribe(subject, queue=queue_group, cb=_handler)
        logger.info("Subscribed to NATS subject", subject=subject, queue=queue_group)

    async def _ensure_streams(self) -> None:
        """Create or update JetStream streams."""
        from nats.js.api import StreamConfig

        for name, config in STREAMS.items():
            try:
                await self._js.add_stream(
                    StreamConfig(
                        name=name,
                        subjects=config["subjects"],
                        max_msgs=config.get("max_msgs", -1),
                        max_age=config.get("max_age", -1),
                    )
                )
                logger.info("JetStream stream ensured", stream=name)
            except Exception as exc:
                # Stream may already exist
                logger.debug("Stream ensure skipped", stream=name, note=str(exc))


# Subjects
class Subjects:
    ORCHESTRATION_REQUEST = "eaap.orchestration.request"
    ORCHESTRATION_RESPONSE = "eaap.orchestration.response"
    DOMAIN_DELEGATE = "eaap.domain.{domain}.delegate"
    DOMAIN_RESPONSE = "eaap.domain.{domain}.response"
    GOVERNANCE_EVALUATE = "eaap.governance.evaluate"
    GOVERNANCE_DECISION = "eaap.governance.decision"
    APPROVAL_REQUEST = "eaap.approval.request"
    APPROVAL_DECISION = "eaap.approval.decision"
    EXECUTION_TOKEN_ISSUED = "eaap.execution.token.issued"
    GATEWAY_EXECUTE = "eaap.execution.gateway.execute"
    AUDIT_EVENT = "eaap.audit.event"

    @staticmethod
    def domain_delegate(domain: str) -> str:
        return f"eaap.domain.{domain}.delegate"

    @staticmethod
    def domain_response(domain: str) -> str:
        return f"eaap.domain.{domain}.response"


# Module-level singleton
_bus = EventBus()


async def get_bus() -> EventBus:
    """Get the module-level event bus singleton."""
    if _bus._nc is None:
        await _bus.connect()
    return _bus
