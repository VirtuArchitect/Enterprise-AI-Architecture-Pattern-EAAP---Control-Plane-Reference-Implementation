"""EAAP Policy Engine Service - FastAPI entry point."""

import os
from typing import List

from eaap_shared.logging import configure_logging, get_logger
from eaap_shared.models import (
    DomainRecommendation,
    ErrorResponse,
    OrchestrationRequest,
    PolicyViolation,
    ServiceHealth,
)
from eaap_shared.observability import instrument_fastapi_app
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .policies import PolicyEngine

SERVICE_NAME = "eaap-policy-engine"
SERVICE_VERSION = "1.0.0"

configure_logging(SERVICE_NAME, os.getenv("LOG_LEVEL", "INFO"))
logger = get_logger(__name__)
DEFAULT_CORS_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000"

app = FastAPI(
    title="EAAP Policy Engine",
    description=(
        "EAAP Control Plane - Organisational Policy Engine. "
        "Evaluates site-specific policies (maintenance windows, blast radius limits, "
        "change request requirements) that supplement EAAP governing rules."
    ),
    version=SERVICE_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", DEFAULT_CORS_ORIGINS).split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

instrument_fastapi_app(app, SERVICE_NAME)

_engine = PolicyEngine()


class PolicyEvaluationRequest(BaseModel):
    request: OrchestrationRequest
    recommendations: List[DomainRecommendation]


class PolicyEvaluationResponse(BaseModel):
    violations: List[PolicyViolation]
    has_blocking_violations: bool
    violation_count: int
    policy_pack_id: str
    policy_version: str


@app.post(
    "/v1/policy/evaluate",
    response_model=PolicyEvaluationResponse,
    tags=["policy"],
    summary="Evaluate organisational policies",
)
async def evaluate_policy(payload: PolicyEvaluationRequest) -> PolicyEvaluationResponse:
    violations = _engine.evaluate(payload.request, payload.recommendations)
    return PolicyEvaluationResponse(
        violations=violations,
        has_blocking_violations=_engine.has_blocking_violations(violations),
        violation_count=len(violations),
        policy_pack_id=_engine.policy_pack.pack_id,
        policy_version=_engine.policy_pack.version,
    )


@app.get("/health", response_model=ServiceHealth, tags=["health"])
async def health_check() -> ServiceHealth:
    return ServiceHealth(
        service=SERVICE_NAME,
        version=SERVICE_VERSION,
        status="healthy",
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled exception", exc_info=exc)
    error = ErrorResponse(code="INTERNAL_ERROR", message="Policy engine error.")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error.model_dump(mode="json"),
    )
