"""Policy definitions and evaluation engine.

Organisational policies supplement EAAP governing rules with site-specific
constraints. Policies are evaluated after governing rules and can add
violations or warnings to the governance decision.
"""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from eaap_shared.enums import BlastRadius
from eaap_shared.logging import get_logger
from eaap_shared.models import DomainRecommendation, OrchestrationRequest, PolicyViolation

logger = get_logger(__name__)


@dataclass(frozen=True)
class PolicyPack:
    """Site-selectable policy bundle and version marker."""

    pack_id: str
    version: str
    rules: set[str]
    strict_change_request: bool = False


POLICY_PACKS = {
    "balanced": PolicyPack(
        pack_id="balanced",
        version="2026.08-balanced",
        rules={"POL-001", "POL-002", "POL-003"},
        strict_change_request=False,
    ),
    "strict": PolicyPack(
        pack_id="strict",
        version="2026.08-strict",
        rules={"POL-001", "POL-002", "POL-003"},
        strict_change_request=True,
    ),
    "autopilot": PolicyPack(
        pack_id="autopilot",
        version="2026.08-autopilot",
        rules={"POL-001", "POL-002"},
        strict_change_request=False,
    ),
}


def load_policy_pack() -> PolicyPack:
    """Load policy pack selection from JSON file or built-in pack id."""

    pack_file = os.getenv("EAAP_POLICY_PACK_FILE", "").strip()
    if pack_file:
        payload = json.loads(Path(pack_file).read_text(encoding="utf-8"))
        return PolicyPack(
            pack_id=payload["pack_id"],
            version=payload["version"],
            rules=set(payload.get("rules", [])),
            strict_change_request=bool(payload.get("strict_change_request", False)),
        )
    pack_id = os.getenv("EAAP_POLICY_PACK", "balanced").strip().lower()
    if pack_id not in POLICY_PACKS:
        logger.warning("Unknown EAAP_POLICY_PACK; falling back to balanced", pack_id=pack_id)
        pack_id = "balanced"
    return POLICY_PACKS[pack_id]


class PolicyRule(ABC):
    """Abstract base for an organisational policy rule."""

    @property
    @abstractmethod
    def policy_id(self) -> str:
        """Unique policy identifier."""

    @property
    @abstractmethod
    def policy_name(self) -> str:
        """Human-readable policy name."""

    @property
    @abstractmethod
    def blocking(self) -> bool:
        """If True, violation blocks execution."""

    @abstractmethod
    def evaluate(
        self,
        request: OrchestrationRequest,
        recommendations: List[DomainRecommendation],
    ) -> Optional[PolicyViolation]:
        """Evaluate the policy. Return a violation if the policy is breached, else None."""


class MaintenanceWindowPolicy(PolicyRule):
    """Block infrastructure-modifying actions outside approved maintenance windows."""

    @property
    def policy_id(self) -> str:
        return "POL-001"

    @property
    def policy_name(self) -> str:
        return "Maintenance Window Enforcement"

    @property
    def blocking(self) -> bool:
        return True

    def evaluate(
        self,
        request: OrchestrationRequest,
        recommendations: List[DomainRecommendation],
    ) -> Optional[PolicyViolation]:
        requires_write = any(r.rollback_steps for r in recommendations)
        if not requires_write:
            return None

        maintenance_window = request.context.get("maintenance_window")
        environment = request.context.get("environment", "production")
        if environment != "production":
            return None

        if not maintenance_window:
            return PolicyViolation(
                correlation_id=request.correlation_id,
                policy_id=self.policy_id,
                policy_name=self.policy_name,
                violation_description=(
                    "Infrastructure-modifying request in production environment has no "
                    "maintenance_window specified in context. Production changes require "
                    "an approved maintenance window."
                ),
                blocking=self.blocking,
                remediation_guidance=(
                    "Add 'maintenance_window' to request context, e.g.: "
                    "'maintenance_window': 'Saturday 02:00-06:00 UTC'"
                ),
            )
        return None


class BlastRadiusPlatformPolicy(PolicyRule):
    """Require explicit PLATFORM blast radius justification."""

    @property
    def policy_id(self) -> str:
        return "POL-002"

    @property
    def policy_name(self) -> str:
        return "Platform Blast Radius Justification Required"

    @property
    def blocking(self) -> bool:
        return True

    def evaluate(
        self,
        request: OrchestrationRequest,
        recommendations: List[DomainRecommendation],
    ) -> Optional[PolicyViolation]:
        platform_blast = any(r.blast_radius == BlastRadius.PLATFORM for r in recommendations)
        if not platform_blast:
            return None

        justification = request.context.get("platform_blast_justification")
        if not justification:
            return PolicyViolation(
                correlation_id=request.correlation_id,
                policy_id=self.policy_id,
                policy_name=self.policy_name,
                violation_description=(
                    "One or more domain recommendations assess PLATFORM blast radius. "
                    "A written justification is required in request context."
                ),
                blocking=self.blocking,
                remediation_guidance=(
                    "Add 'platform_blast_justification' to request context with a "
                    "written justification for why platform-wide impact is acceptable."
                ),
            )
        return None


class ChangeRequestRequiredPolicy(PolicyRule):
    """Production changes must reference a valid change request."""

    def __init__(self, blocking: bool = False) -> None:
        self._blocking = blocking

    @property
    def policy_id(self) -> str:
        return "POL-003"

    @property
    def policy_name(self) -> str:
        return "Change Request Reference Required for Production"

    @property
    def blocking(self) -> bool:
        return self._blocking

    def evaluate(
        self,
        request: OrchestrationRequest,
        recommendations: List[DomainRecommendation],
    ) -> Optional[PolicyViolation]:
        environment = request.context.get("environment", "")
        requires_write = any(r.rollback_steps for r in recommendations)
        if environment != "production" or not requires_write:
            return None

        if not request.change_request_id:
            return PolicyViolation(
                correlation_id=request.correlation_id,
                policy_id=self.policy_id,
                policy_name=self.policy_name,
                violation_description=(
                    "Production infrastructure change has no change_request_id. "
                    "All production changes should reference an ITSM change request."
                ),
                blocking=self.blocking,
                remediation_guidance="Add change_request_id to the orchestration request.",
            )
        return None


class PolicyEngine:
    """Evaluates all registered organisational policies."""

    def __init__(
        self,
        policies: Optional[List[PolicyRule]] = None,
        policy_pack: Optional[PolicyPack] = None,
    ) -> None:
        self.policy_pack = policy_pack or load_policy_pack()
        self._policies: List[PolicyRule] = policies or self._build_policies(self.policy_pack)

    @staticmethod
    def _build_policies(policy_pack: PolicyPack) -> List[PolicyRule]:
        policies: list[PolicyRule] = []
        if "POL-001" in policy_pack.rules:
            policies.append(MaintenanceWindowPolicy())
        if "POL-002" in policy_pack.rules:
            policies.append(BlastRadiusPlatformPolicy())
        if "POL-003" in policy_pack.rules:
            policies.append(
                ChangeRequestRequiredPolicy(blocking=policy_pack.strict_change_request)
            )
        return policies

    def evaluate(
        self,
        request: OrchestrationRequest,
        recommendations: List[DomainRecommendation],
    ) -> List[PolicyViolation]:
        """Evaluate all policies and return list of violations."""
        violations: List[PolicyViolation] = []
        for policy in self._policies:
            try:
                violation = policy.evaluate(request, recommendations)
                if violation:
                    violations.append(violation)
                    logger.warning(
                        "Policy violation detected",
                        policy_id=policy.policy_id,
                        policy_name=policy.policy_name,
                        blocking=policy.blocking,
                        correlation_id=request.correlation_id,
                    )
            except Exception as exc:
                logger.error(
                    "Policy evaluation failed",
                    policy_id=policy.policy_id,
                    exc_info=exc,
                )
        return violations

    def has_blocking_violations(self, violations: List[PolicyViolation]) -> bool:
        return any(v.blocking for v in violations)
