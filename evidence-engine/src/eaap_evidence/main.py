"""EAAP Evidence Engine Service - FastAPI entry point."""

import os

from eaap_shared.enums import DomainType, EvidenceClass
from eaap_shared.logging import configure_logging, get_logger
from eaap_shared.models import ErrorResponse, EvidenceBundle, ServiceHealth
from eaap_shared.observability import instrument_fastapi_app
from eaap_shared.provenance import (
    document_sha256,
    evidence_signature_payload,
    require_evidence_signature,
    verify_evidence_signature,
)
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .ingestion.document_ingester import DocumentIngester, DocumentMetadata
from .retriever import EvidenceRetriever

SERVICE_NAME = "eaap-evidence-engine"
SERVICE_VERSION = "1.0.0"

configure_logging(SERVICE_NAME, os.getenv("LOG_LEVEL", "INFO"))
logger = get_logger(__name__)
DEFAULT_CORS_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000"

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
    allow_origins=os.getenv("CORS_ORIGINS", DEFAULT_CORS_ORIGINS).split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

instrument_fastapi_app(app, SERVICE_NAME)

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
    signer: str | None = None
    signature: str | None = None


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
    document_hash = document_sha256(payload.text)
    provenance_status = "unsigned"
    if payload.signature or require_evidence_signature():
        if not payload.signer or not payload.signature:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Signed evidence ingestion requires signer and signature.",
            )
        signing_key = os.getenv("EVIDENCE_INGESTION_SIGNING_KEY", "")
        if not signing_key:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="EVIDENCE_INGESTION_SIGNING_KEY is not configured.",
            )
        signature_payload = evidence_signature_payload(
            document_hash=document_hash,
            source=payload.source,
            evidence_class=payload.evidence_class.value,
            domain=payload.domain.value,
            document_title=payload.document_title,
            signer=payload.signer,
        )
        if not verify_evidence_signature(signature_payload, payload.signature, signing_key):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Evidence document signature verification failed.",
            )
        provenance_status = "verified"

    metadata = DocumentMetadata(
        source=payload.source,
        evidence_class=payload.evidence_class,
        domain=payload.domain,
        document_title=payload.document_title,
        chunk_index=0,
        total_chunks=1,
        document_hash=document_hash,
        signer=payload.signer,
        signature=payload.signature,
        provenance_status=provenance_status,
    )
    result = await _ingester.ingest_text(payload.text, metadata)
    return {
        "source": result.source,
        "chunks_ingested": result.chunks_ingested,
        "success": result.success,
        "errors": result.errors,
        "document_hash": document_hash,
        "provenance_status": provenance_status,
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
