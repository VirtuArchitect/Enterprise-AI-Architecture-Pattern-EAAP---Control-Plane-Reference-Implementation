"""Document ingestion pipeline for the EAAP knowledge base.

Ingests vendor documentation, framework references, and best practice
documents into Qdrant. Classifies each chunk by evidence class at
ingestion time so retrieval is pre-classified.

Supports air-gapped operation: all processing is local.
"""

from __future__ import annotations

import hashlib
import os
import uuid
from dataclasses import dataclass, field
from typing import Any, List, Optional

from eaap_shared.enums import DomainType, EvidenceClass
from eaap_shared.logging import get_logger
from eaap_shared.provenance import document_sha256

logger = get_logger(__name__)

QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "512"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "64"))


@dataclass
class DocumentMetadata:
    """Metadata attached to an ingested document chunk."""
    source: str                  # Document ID or URL
    evidence_class: EvidenceClass
    domain: DomainType
    document_title: str
    chunk_index: int
    total_chunks: int
    document_hash: str = ""      # SHA-256 of full document for dedup
    signer: str | None = None
    signature: str | None = None
    provenance_status: str = "unsigned"


@dataclass
class IngestResult:
    source: str
    domain: DomainType
    chunks_ingested: int
    chunks_skipped: int
    errors: List[str] = field(default_factory=list)
    success: bool = True


class DocumentIngester:
    """Ingests documents into the EAAP Qdrant knowledge base.

    Documents are chunked, embedded, and stored with evidence class metadata.
    All embeddings are generated locally (air-gapped compatible).
    """

    def __init__(self) -> None:
        self._client = self._init_client()

    def _init_client(self) -> Optional[Any]:
        try:
            from qdrant_client import QdrantClient
            client = QdrantClient(url=QDRANT_URL)
            logger.info("Qdrant ingestion client initialised")
            return client
        except Exception as exc:
            logger.warning("Qdrant unavailable for ingestion", error=str(exc))
            return None

    async def ingest_text(
        self,
        text: str,
        metadata: DocumentMetadata,
    ) -> IngestResult:
        """Ingest a text document into the knowledge base."""
        if not self._client:
            return IngestResult(
                source=metadata.source,
                domain=metadata.domain,
                chunks_ingested=0,
                chunks_skipped=0,
                errors=["Qdrant client not available"],
                success=False,
            )

        doc_hash = metadata.document_hash or document_sha256(text)
        chunks = self._chunk_text(text)
        collection = self._collection_name(metadata.domain)
        await self._ensure_collection(collection)

        ingested = 0
        skipped = 0
        errors: List[str] = []

        for i, chunk in enumerate(chunks):
            try:
                embedding = await self._embed(chunk)
                payload = {
                    "source": metadata.source,
                    "evidence_class": metadata.evidence_class.value,
                    "domain": metadata.domain.value,
                    "document_title": metadata.document_title,
                    "text": chunk,
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                    "document_hash": doc_hash,
                    "signer": metadata.signer,
                    "signature": metadata.signature,
                    "provenance_status": metadata.provenance_status,
                    "claim": chunk[:200],
                }
                point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{doc_hash}:{i}"))
                from qdrant_client.models import PointStruct
                self._client.upsert(
                    collection_name=collection,
                    points=[PointStruct(id=point_id, vector=embedding, payload=payload)],
                )
                ingested += 1
            except Exception as exc:
                errors.append(f"Chunk {i}: {exc}")
                skipped += 1

        logger.info(
            "Document ingested",
            source=metadata.source,
            domain=metadata.domain.value,
            chunks=ingested,
            skipped=skipped,
        )
        return IngestResult(
            source=metadata.source,
            domain=metadata.domain,
            chunks_ingested=ingested,
            chunks_skipped=skipped,
            errors=errors,
            success=len(errors) == 0,
        )

    def _chunk_text(self, text: str) -> List[str]:
        """Split text into overlapping chunks."""
        words = text.split()
        chunks: List[str] = []
        start = 0
        while start < len(words):
            end = start + CHUNK_SIZE
            chunk = " ".join(words[start:end])
            chunks.append(chunk)
            start += CHUNK_SIZE - CHUNK_OVERLAP
        return chunks

    async def _embed(self, text: str) -> List[float]:
        try:
            from sentence_transformers import SentenceTransformer
            model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
            return model.encode(text).tolist()
        except Exception:
            return [0.0] * 384

    async def _ensure_collection(self, name: str) -> None:
        try:
            from qdrant_client.models import Distance, VectorParams
            collections = self._client.get_collections().collections
            existing = [c.name for c in collections]
            if name not in existing:
                self._client.create_collection(
                    collection_name=name,
                    vectors_config=VectorParams(size=384, distance=Distance.COSINE),
                )
                logger.info("Qdrant collection created", collection=name)
        except Exception as exc:
            logger.error("Failed to ensure collection", collection=name, exc_info=exc)

    @staticmethod
    def _collection_name(domain: DomainType) -> str:
        return f"eaap-{domain.value}-kb"
