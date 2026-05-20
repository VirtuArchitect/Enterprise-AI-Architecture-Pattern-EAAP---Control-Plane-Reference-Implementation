"""EAAP Policy Engine Service - FastAPI entry point."""

import os
from typing import List

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from eaap_shared.logging import configure_logging, get_logger
from eaap_shared.models import (
    DomainRecommendation,
    ErrorResponse,
    OrchestrationRequest,
    PolicyViolation,
    ServiceHealth,
)

from .policies import PolicyEngine

SERVICE_NAME = "eaap-policy-engine"
SERVICE_VERSION = "1.0.0"

configure_logging(SERVICE_NAME, os.getenv("LOG_LEVEL", "INFO"))
logger = get_logger(__name__)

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
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_engine = PolicyEngine()


class PolicyEvaluationRequest(BaseModel):
    request: OrchestrationRequest
    recommendations: List[DomainRecommendation]


class PolicyEvaluationResponse(BaseModel):
    violations: List[PolicyViolation]
    has_blocking_violations: bool
    violation_count: int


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
