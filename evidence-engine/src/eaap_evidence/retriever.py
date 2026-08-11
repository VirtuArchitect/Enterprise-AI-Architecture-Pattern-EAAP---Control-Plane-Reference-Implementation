"""Evidence Retriever - RAG-powered evidence retrieval from Qdrant vector store.

Retrieves relevant evidence items for a given query, classifies them by
evidence class (EC-1 to EC-5), and returns typed EvidenceItem objects.

Supports air-gapped operation: all embeddings generated locally.
"""

from __future__ import annotations

import os
from typing import Any, List, Optional

from eaap_shared.enums import DomainType, EvidenceClass
from eaap_shared.logging import get_logger
from eaap_shared.models import EvidenceBundle, EvidenceItem

logger = get_logger(__name__)

QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY", "")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")

# Collection names per domain
COLLECTION_NAMES = {
    DomainType.NUTANIX: "eaap-nutanix-kb",
    DomainType.VMWARE: "eaap-vmware-kb",
    DomainType.NETAPP: "eaap-netapp-kb",
    DomainType.COMMVAULT: "eaap-commvault-kb",
    DomainType.WINDOWS: "eaap-windows-kb",
    DomainType.RHEL: "eaap-rhel-kb",
    DomainType.NETWORK: "eaap-network-kb",
    DomainType.SECURITY: "eaap-security-kb",
    DomainType.IDENTITY: "eaap-identity-kb",
    DomainType.DATABASE: "eaap-database-kb",
    DomainType.KUBERNETES: "eaap-kubernetes-kb",
    DomainType.AUTOMATION: "eaap-automation-kb",
    DomainType.ORCHESTRATOR: "eaap-general-kb",
}


class EvidenceRetriever:
    """Retrieves and classifies evidence from the vector knowledge base.

    Phase 2: Uses Qdrant for vector similarity search.
    Falls back gracefully when Qdrant is unavailable (returns empty bundle).
    """

    def __init__(self) -> None:
        self._client = self._init_client()

    def _init_client(self) -> Optional[Any]:
        try:
            from qdrant_client import QdrantClient
            client = QdrantClient(
                url=QDRANT_URL,
                api_key=QDRANT_API_KEY or None,
            )
            logger.info("Qdrant client initialised", url=QDRANT_URL)
            return client
        except Exception as exc:
            logger.warning("Qdrant unavailable - evidence retrieval degraded", error=str(exc))
            return None

    async def retrieve(
        self,
        query: str,
        domain: DomainType,
        top_k: int = 5,
    ) -> EvidenceBundle:
        """Retrieve the top-k most relevant evidence items for a query."""
        if not self._client:
            return self._empty_bundle(domain)

        collection = COLLECTION_NAMES.get(domain, "eaap-general-kb")
        try:
            embedding = await self._embed(query)
            results = self._client.search(
                collection_name=collection,
                query_vector=embedding,
                limit=top_k,
                with_payload=True,
            )
            items = [self._result_to_evidence(r) for r in results]
            if not items:
                return self._empty_bundle(domain)

            from eaap_shared.confidence import (
                compute_evidence_confidence,
                derive_lowest_evidence_class,
            )
            bundle = EvidenceBundle(
                domain=domain,
                items=items,
                aggregate_confidence=0.0,
                lowest_class=derive_lowest_evidence_class(items),
            )
            return bundle.model_copy(
                update={"aggregate_confidence": compute_evidence_confidence(bundle)}
            )
        except Exception as exc:
            logger.error("Evidence retrieval failed", domain=domain.value, exc_info=exc)
            return self._empty_bundle(domain)

    async def _embed(self, text: str) -> List[float]:
        """Generate embedding vector for a text query.

        Phase 2: Uses sentence-transformers locally (air-gapped compatible).
        """
        try:
            from sentence_transformers import SentenceTransformer
            model = SentenceTransformer(EMBEDDING_MODEL)
            return model.encode(text).tolist()
        except Exception:
            # Return a zero vector if embedding unavailable
            return [0.0] * 384

    def _result_to_evidence(self, result: Any) -> EvidenceItem:
        payload = result.payload or {}
        evidence_class_str = payload.get("evidence_class", "EC-3")
        try:
            evidence_class = EvidenceClass(evidence_class_str)
        except ValueError:
            evidence_class = EvidenceClass.BEST_PRACTICE

        return EvidenceItem(
            evidence_class=evidence_class,
            source=payload.get("source", "EAAP Knowledge Base"),
            claim=payload.get("claim", payload.get("text", "")[:300]),
            excerpt=payload.get("text", "")[:500],
            confidence_contribution=float(result.score) if result.score else 0.5,
        )

    def _empty_bundle(self, domain: DomainType) -> EvidenceBundle:
        return EvidenceBundle(
            domain=domain,
            items=[],
            aggregate_confidence=0.0,
            lowest_class=EvidenceClass.ASSUMPTION,
        )
