"""Connector contracts shared by gateway and production validation tooling."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from .enums import DomainType


class ConnectorActionContract(BaseModel):
    """Governance contract for one connector action."""

    name: str
    description: str
    read_only: bool = False
    mutating: bool = False
    dry_run_supported: bool = True
    rollback_required: bool = True
    evidence_required: bool = True


class ConnectorContract(BaseModel):
    """Declarative connector contract used before real vendor adapters are enabled."""

    domain: DomainType
    connector_id: str
    version: str = "1.0.0"
    owner_team: str
    read_only_actions: list[str] = Field(default_factory=list)
    mutating_actions: list[str] = Field(default_factory=list)
    rollback_required_actions: list[str] = Field(default_factory=list)
    dry_run_required_for_mutation: bool = True
    external_change_id_required: bool = True
    evidence_required: bool = True
    notes: str = ""

    def classify_action(self, action: str) -> ConnectorActionContract:
        normalized = action.strip().lower()
        read_only_actions = {item.lower() for item in self.read_only_actions}
        mutating_actions = {item.lower() for item in self.mutating_actions}
        rollback_actions = {item.lower() for item in self.rollback_required_actions}
        read_only = normalized in read_only_actions
        mutating = normalized in mutating_actions
        return ConnectorActionContract(
            name=action,
            description=f"{self.domain.value} connector action '{action}'",
            read_only=read_only,
            mutating=mutating,
            rollback_required=normalized in rollback_actions or mutating,
            evidence_required=self.evidence_required,
        )


def load_connector_contracts(path: str | Path) -> dict[DomainType, ConnectorContract]:
    """Load connector contracts from JSON without adding a YAML dependency."""

    payload: dict[str, Any] = json.loads(Path(path).read_text(encoding="utf-8"))
    contracts = payload.get("connectors", payload)
    iterable = contracts.values() if isinstance(contracts, dict) else contracts
    result: dict[DomainType, ConnectorContract] = {}
    for item in iterable:
        contract = ConnectorContract.model_validate(item)
        result[contract.domain] = contract
    return result
