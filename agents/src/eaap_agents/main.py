"""HTTP service exposing EAAP domain agents to the orchestrator registry."""

from __future__ import annotations

import os
from typing import Any

from eaap_shared.enums import DomainType
from eaap_shared.models import DomainRecommendation, OrchestrationRequest, ServiceHealth
from eaap_shared.observability import instrument_fastapi_app
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel

from .instruction_catalog import InstructionCatalog
from .registry import AgentRegistry
from .vendor_clients import VendorTelemetryClient

SERVICE_NAME = "eaap-agents"
SERVICE_VERSION = "1.0.0"
DEFAULT_CORS_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000"


class AgentRecommendationRequest(BaseModel):
    """Request sent by the orchestrator to a domain agent endpoint."""

    domain: DomainType
    request: OrchestrationRequest


class AgentRecommendationResponse(BaseModel):
    """Canonical domain recommendation response wrapper."""

    recommendation: DomainRecommendation


app = FastAPI(
    title="EAAP Domain Agent Service",
    version=SERVICE_VERSION,
    description=(
        "HTTP adapter for EAAP-ARCH-001 domain agents. Receives orchestrator "
        "delegations and returns canonical DomainRecommendation payloads."
    ),
)

instrument_fastapi_app(app, SERVICE_NAME)

_registry = AgentRegistry()
_catalog = InstructionCatalog()
_vendor_client = VendorTelemetryClient()


@app.get("/health", response_model=ServiceHealth, tags=["health"])
async def health_check() -> ServiceHealth:
    loaded_profiles = sum(1 for profile in _catalog.manifest() if profile["loaded"])
    return ServiceHealth(
        service=SERVICE_NAME,
        version=SERVICE_VERSION,
        status="healthy",
        dependencies={
            "registered_agents": str(len(_registry.available_domains())),
            "instruction_profiles_loaded": str(loaded_profiles),
            "instruction_dir": _catalog.instruction_dir or "not-configured",
        },
    )


@app.get("/capabilities", tags=["agents"])
async def capabilities() -> dict[str, Any]:
    return {
        "service": SERVICE_NAME,
        "registered_agents": _registry.capabilities(),
        "instruction_profiles": _catalog.manifest(),
    }


@app.post(
    "/recommend",
    response_model=AgentRecommendationResponse,
    tags=["agents"],
    status_code=status.HTTP_200_OK,
)
async def recommend(payload: AgentRecommendationRequest) -> AgentRecommendationResponse:
    agent = _registry.get(payload.domain)
    if agent is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No EAAP domain agent registered for '{payload.domain.value}'.",
        )

    recommendation = await agent.receive(payload.request)
    vendor_telemetry = await _vendor_client.fetch_health(payload.domain)
    profile = _catalog.profile_for(payload.domain)
    recommendation = recommendation.model_copy(
        update={
            "metadata": {
                **recommendation.metadata,
                "vendor_integration": vendor_telemetry,
                "instruction_profile": profile.as_metadata(),
                "agent_service": {
                    "service": SERVICE_NAME,
                    "version": SERVICE_VERSION,
                    "mode": os.getenv("EAAP_AGENT_MODE", "deterministic"),
                },
            }
        }
    )
    return AgentRecommendationResponse(recommendation=recommendation)
