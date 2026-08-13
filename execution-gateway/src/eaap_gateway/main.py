"""EAAP Execution Gateway - FastAPI application entry point."""

import os

from eaap_shared.logging import configure_logging, get_logger
from eaap_shared.models import ErrorResponse, ServiceHealth
from eaap_shared.observability import instrument_fastapi_app
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .routers import gateway_router

SERVICE_NAME = "eaap-execution-gateway"
SERVICE_VERSION = "1.0.0"

configure_logging(SERVICE_NAME, os.getenv("LOG_LEVEL", "INFO"))
logger = get_logger(__name__)
DEFAULT_CORS_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000"

app = FastAPI(
    title="EAAP Execution Gateway",
    description=(
        "EAAP Control Plane - Automation Gateway. "
        "The sole permitted execution interface between the AI governance layer "
        "and infrastructure connectors (GR-007). "
        "Enforces deny-by-default, RBAC, token validation, idempotency, "
        "and immutable audit logging."
    ),
    version=SERVICE_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", DEFAULT_CORS_ORIGINS).split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

instrument_fastapi_app(app, SERVICE_NAME)

app.include_router(gateway_router.router, prefix="/v1/gateway", tags=["gateway"])


@app.get("/health", response_model=ServiceHealth, tags=["health"])
async def health_check() -> ServiceHealth:
    return ServiceHealth(
        service=SERVICE_NAME,
        version=SERVICE_VERSION,
        status="healthy",
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled exception", exc_info=exc, path=str(request.url))
    error = ErrorResponse(
        code="INTERNAL_ERROR",
        message="An unexpected error occurred in the execution gateway.",
        detail=str(exc) if os.getenv("DEBUG") else None,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error.model_dump(mode="json"),
    )
