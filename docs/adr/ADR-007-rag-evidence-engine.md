# ADR-007: Qdrant + Sentence-Transformers for RAG Evidence Retrieval

**Status:** Accepted  
**Date:** 2026-05-16  
**EAAP Document Reference:** EAAP-ARCH-004 v1.0 (Functional Architecture)  

---

## Decision

Use Qdrant as the vector store and `sentence-transformers/all-MiniLM-L6-v2` as the embedding model for the RAG evidence retrieval engine.

## Rationale

### Qdrant
- Written in Rust: small memory footprint, no JVM
- Docker image ~100MB — air-gapped deployable
- gRPC + REST API; integrates with FastAPI trivially
- Per-collection filtering enables domain-scoped retrieval (GR-010: domain isolation)

### Sentence-Transformers
- Local model — no external API call required
- `all-MiniLM-L6-v2` is 22MB — practical for air-gapped deployment
- 384-dimension embeddings balance quality vs. storage cost
- Generates embeddings at ingestion and retrieval time locally

### Evidence Class at Ingestion
Each document chunk is classified at ingestion time (EC-1 to EC-5), not at retrieval time. This means the confidence contribution is deterministic and auditable — a vector match cannot arbitrarily claim EC-1 status.

## Consequences

- RAG retrieval gracefully degrades to empty bundle when Qdrant is unavailable
- Domain agents fall back to hardcoded evidence items (Phase 1 behaviour)
- Document ingestion pipeline is a separate process, not inline with the agent
- Periodic re-ingestion required when vendor documentation is updated
