"""Evidence provenance and signature helpers."""

from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class EvidenceProvenance:
    document_hash: str
    signer: str | None = None
    signature: str | None = None
    status: str = "unsigned"


def document_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def evidence_signature_payload(
    *,
    document_hash: str,
    source: str,
    evidence_class: str,
    domain: str,
    document_title: str,
    signer: str,
) -> str:
    return "\n".join(
        [
            document_hash,
            source,
            evidence_class,
            domain,
            document_title,
            signer,
        ]
    )


def sign_evidence_payload(payload: str, key: str) -> str:
    return hmac.new(key.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_evidence_signature(payload: str, signature: str, key: str) -> bool:
    expected = sign_evidence_payload(payload, key)
    return hmac.compare_digest(expected, signature)


def require_evidence_signature() -> bool:
    return os.getenv("EVIDENCE_REQUIRE_SIGNATURE", "false").strip().lower() == "true"

