"""Tests for the HTTP domain agent service."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "shared" / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from eaap_agents import main as agent_main  # noqa: E402
from eaap_agents.instruction_catalog import InstructionCatalog  # noqa: E402


def test_recommend_returns_canonical_recommendation_with_instruction_metadata(tmp_path):
    instruction = tmp_path / "vSphere Design & Operations Assistant.txt"
    instruction.write_text(
        "You assist with architecture, design, operations, troubleshooting, automation.",
        encoding="utf-8",
    )
    agent_main._catalog = InstructionCatalog(str(tmp_path))

    client = TestClient(agent_main.app)
    response = client.post(
        "/recommend",
        json={
            "domain": "vmware",
            "request": {
                "submitted_by": "operator@enterprise.com",
                "tenant_id": "tenant-test-001",
                "intent": "Assess whether a vSphere VM restore should be automated",
                "context": {"accountability_d2_owner": "platform-ops"},
            },
        },
    )

    assert response.status_code == 200
    recommendation = response.json()["recommendation"]
    assert recommendation["domain"] == "vmware"
    assert recommendation["correlation_id"]
    assert recommendation["evidence"]["items"]
    profile = recommendation["metadata"]["instruction_profile"]
    assert profile["loaded"] is True
    assert profile["filename"] == "vSphere Design & Operations Assistant.txt"
    assert profile["sha256"]


def test_unknown_domain_is_rejected():
    client = TestClient(agent_main.app)
    response = client.post(
        "/recommend",
        json={
            "domain": "orchestrator",
            "request": {
                "submitted_by": "operator@enterprise.com",
                "tenant_id": "tenant-test-001",
                "intent": "General request",
            },
        },
    )

    assert response.status_code == 404
