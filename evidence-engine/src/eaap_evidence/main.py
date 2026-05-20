"""EAAP Evidence Engine Service - FastAPI entry point."""

import os
from typing import List, Optional

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from eaap_shared.enums import DomainType, EvidenceClass
from eaap_shared.logging import configure_logging, get_logger
from eaap_shared.models import ErrorResponse, EvidenceBundle, ServiceHealth

from .ingestion.document_ingester import DocumentIngester, DocumentMetadata
from .retriever import EvidenceRetriever

SERVICE_NAME = "eaap-evidence-engine"
SERVICE_VERSION = "1.0.0"

configure_logging(SERVICE_NAME, os.getenv("LOG_LEVEL", "INFO"))
logger = get_logger(__name__)

app = FastAPI(
    title="EAAP Evidence Engine",
    description=(
        "EAAP Control Plane - Evidence Engine. "
        "RAG-powered evidence retrieval from vendor documentation, framework references, "
        "and best practice knowledge bases. Supports air-gapped operation with local embeddings."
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

_retriever = EvidenceRetriever()
_ingester = DocumentIngester()


class RetrievalRequest(BaseModel):
    query: str
    domain: DomainType
    top_k: int = 5


class IngestRequest(BaseModel):
    text: str
    source: str
    evidence_class: EvidenceClass
    domain: DomainType
    document_title: str


@app.post(
    "/v1/evidence/retrieve",
    response_model=EvidenceBundle,
    tags=["evidence"],
    summary="Retrieve evidence for a query",
)
async def retrieve_evidence(payload: RetrievalRequest) -> EvidenceBundle:
    return await _retriever.retrieve(payload.query, payload.domain, payload.top_k)


@app.post(
    "/v1/evidence/ingest",
    tags=["evidence"],
    summary="Ingest a document into the knowledge base",
    status_code=status.HTTP_201_CREATED,
)
async def ingest_document(payload: IngestRequest) -> dict:
    metadata = DocumentMetadata(
        source=payload.source,
        evidence_class=payload.evidence_class,
        domain=payload.domain,
        document_title=payload.document_title,
        chunk_index=0,
        total_chunks=1,
    )
    result = await _ingester.ingest_text(payload.text, metadata)
    return {
        "source": result.source,
        "chunks_ingested": result.chunks_ingested,
        "success": result.success,
        "errors": result.errors,
    }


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
    error = ErrorResponse(code="INTERNAL_ERROR", message="Evidence engine error.")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error.model_dump(mode="json"),
    )
