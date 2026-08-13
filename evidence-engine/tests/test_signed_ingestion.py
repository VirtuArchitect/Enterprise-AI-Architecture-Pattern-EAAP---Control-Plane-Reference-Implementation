"""Tests for signed evidence ingestion provenance."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "shared" / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from eaap_evidence import main as evidence_main  # noqa: E402
from eaap_shared.provenance import (  # noqa: E402
    document_sha256,
    evidence_signature_payload,
    sign_evidence_payload,
)


class StubIngester:
    async def ingest_text(self, text, metadata):
        class Result:
            source = metadata.source
            chunks_ingested = 1
            success = True
            errors = []

        return Result()


@pytest.fixture(autouse=True)
def stub_ingester(monkeypatch):
    monkeypatch.setattr(evidence_main, "_ingester", StubIngester())


def _payload() -> dict:
    return {
        "text": "Vendor-supported evidence text.",
        "source": "vendor-doc-001",
        "evidence_class": "EC-1",
        "domain": "vmware",
        "document_title": "VMware Operations Guide",
    }


def test_unsigned_ingestion_allowed_when_signature_not_required(monkeypatch):
    monkeypatch.setenv("EVIDENCE_REQUIRE_SIGNATURE", "false")

    response = TestClient(evidence_main.app).post("/v1/evidence/ingest", json=_payload())

    assert response.status_code == 201
    assert response.json()["provenance_status"] == "unsigned"


def test_signature_required_blocks_unsigned_documents(monkeypatch):
    monkeypatch.setenv("EVIDENCE_REQUIRE_SIGNATURE", "true")
    monkeypatch.setenv("EVIDENCE_INGESTION_SIGNING_KEY", "signing-key")

    response = TestClient(evidence_main.app).post("/v1/evidence/ingest", json=_payload())

    assert response.status_code == 400


def test_valid_signature_marks_provenance_verified(monkeypatch):
    monkeypatch.setenv("EVIDENCE_REQUIRE_SIGNATURE", "true")
    monkeypatch.setenv("EVIDENCE_INGESTION_SIGNING_KEY", "signing-key")
    payload = _payload()
    signer = "eaap-doc-control"
    signature_payload = evidence_signature_payload(
        document_hash=document_sha256(payload["text"]),
        source=payload["source"],
        evidence_class=payload["evidence_class"],
        domain=payload["domain"],
        document_title=payload["document_title"],
        signer=signer,
    )
    payload["signer"] = signer
    payload["signature"] = sign_evidence_payload(signature_payload, "signing-key")

    response = TestClient(evidence_main.app).post("/v1/evidence/ingest", json=payload)

    assert response.status_code == 201
    assert response.json()["provenance_status"] == "verified"
    assert response.json()["document_hash"] == document_sha256(payload["text"])

