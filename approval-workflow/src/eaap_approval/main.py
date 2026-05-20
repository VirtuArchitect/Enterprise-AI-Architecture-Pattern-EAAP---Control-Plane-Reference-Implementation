"""EAAP Approval Workflow Service - FastAPI application entry point."""

import os

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from eaap_shared.logging import configure_logging, get_logger
from eaap_shared.models import ErrorResponse, ServiceHealth

from .routers.approval_router import router as approval_router

SERVICE_NAME = "eaap-approval-workflow"
SERVICE_VERSION = "1.0.0"

configure_logging(SERVICE_NAME, os.getenv("LOG_LEVEL", "INFO"))
logger = get_logger(__name__)

app = FastAPI(
    title="EAAP Approval Workflow Service",
    description=(
        "EAAP Control Plane - Approval Workflow Service. "
        "Manages T1/T2/T3 approval requests with time-bounded windows. "
        "Stale approvals are automatically expired to prevent abuse (EAAP-OPS-001)."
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

app.include_router(approval_router, prefix="/v1/approvals", tags=["approvals"])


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
    error = ErrorResponse(
        code="INTERNAL_ERROR",
        message="An unexpected error occurred in the approval workflow service.",
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error.model_dump(mode="json"),
    )
