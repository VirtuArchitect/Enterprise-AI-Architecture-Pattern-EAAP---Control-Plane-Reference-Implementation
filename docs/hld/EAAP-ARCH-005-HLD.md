# EAAP Control Plane - High Level Design

**Document ID:** EAAP-CP-HLD-001  
**Version:** 1.0  
**Date:** 2026-05-16  
**Status:** Draft  
**Parent Document:** EAAP-ARCH-005 v1.0 Draft (Functional Architecture HLD)  
**EAAP References:** EAAP-ARCH-001, 002, 003, 003A, 004, 005, 006  

---

## 1. Platform Overview

The EAAP Control Plane is the reference implementation of the EAAP framework. It provides deterministic AI governance, orchestration, validation, and execution control for operational enterprise environments.

The platform is **not a chatbot**. It is a governance and orchestration system that:
- Receives structured requests for AI-assisted operational decisions
- Routes them through mandatory governance evaluation (GR-001 to GR-011)
- Produces a single authoritative, evidence-backed recommendation
- Controls execution through a mandatory human approval workflow
- Records an immutable audit trail of every decision and action

---

## 2. Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    EAAP Control Plane                           │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │                   LAYER 1: Orchestration                  │   │
│  │  ┌─────────────────────────────────────────────────┐     │   │
│  │  │  Orchestrator (EAAP-ARCH-003)                   │     │   │
│  │  │  Intent → Delegate → Aggregate → Govern → Output│     │   │
│  │  └─────────────────────────────────────────────────┘     │   │
│  └──────────────────────────────────────────────────────────┘   │
│                              │                                    │
│  ┌───────────────────────────▼──────────────────────────────┐   │
│  │                   LAYER 2: Governance                     │   │
│  │  ┌────────────────────┐  ┌───────────────────────────┐   │   │
│  │  │  Governance Engine │  │  Policy Engine            │   │   │
│  │  │  GR-001 to GR-011  │  │  Organisational Policies  │   │   │
│  │  └────────────────────┘  └───────────────────────────┘   │   │
│  └──────────────────────────────────────────────────────────┘   │
│                              │                                    │
│  ┌───────────────────────────▼──────────────────────────────┐   │
│  │              LAYER 3: Domain Intelligence                 │   │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐   │   │
│  │  │ Nutanix  │ │ VMware   │ │ NetApp   │ │ K8s      │   │   │
│  │  │  Agent   │ │  Agent   │ │  Agent   │ │  Agent   │   │   │
│  │  └──────────┘ └──────────┘ └──────────┘ └──────────┘   │   │
│  │  (Each: IntentReceiver│EvidenceClassifier│ConfEval│Rec) │   │
│  └──────────────────────────────────────────────────────────┘   │
│                              │                                    │
│  ┌───────────────────────────▼──────────────────────────────┐   │
│  │          LAYER 4: Knowledge & Evidence                    │   │
│  │  ┌────────────────┐  ┌──────────────────────────────┐   │   │
│  │  │  Evidence       │  │  RAG / Vector Store          │   │   │
│  │  │  Engine         │  │  (Qdrant)                    │   │   │
│  │  └────────────────┘  └──────────────────────────────┘   │   │
│  └──────────────────────────────────────────────────────────┘   │
│                              │                                    │
│  ┌───────────────────────────▼──────────────────────────────┐   │
│  │               LAYER 5: Execution                          │   │
│  │  ┌──────────────────────────────────────────────────┐   │   │
│  │  │  Automation Gateway (GR-007 - SOLE INTERFACE)    │   │   │
│  │  │  PLAN → APPROVE → EXECUTE → AUDIT                │   │   │
│  │  │  Token Validation │ Action Allowlist │ Connectors │   │   │
│  │  └──────────────────────────────────────────────────┘   │   │
│  └──────────────────────────────────────────────────────────┘   │
│                              │                                    │
│  ┌───────────────────────────▼──────────────────────────────┐   │
│  │            LAYER 6: Audit & Traceability                  │   │
│  │  ┌────────────────────────────────────────────────┐      │   │
│  │  │  Immutable Audit Service (GR-008)              │      │   │
│  │  │  Cryptographically chained event records       │      │   │
│  │  │  Append-only PostgreSQL store                  │      │   │
│  │  └────────────────────────────────────────────────┘      │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘

Supporting: Event Bus (NATS) │ Vault │ Observability (OTEL/Prom/Grafana)
```

---

## 3. EAAP-ARCH-003 Decision Flow (Implemented)

The orchestration pipeline implements the full EAAP-ARCH-003 decision flow:

```
OrchestrationRequest
       │
       ▼
1. Intent Classification     ─── keyword/LLM → DomainType[]
       │
       ▼
2. Domain Delegation         ─── AgentRegistry.delegate() → DomainRecommendation[]
       │
       ▼
3. Evidence Aggregation      ─── EvidenceBundle × domains → aggregate confidence
       │
       ▼
4. Conflict Detection        ─── blast radius + semantic divergence → ConflictRecord[]
       │
       ▼
5. Conflict Resolution       ─── GR-006 MOST_CONSERVATIVE → ConflictRecord[resolved]
       │
       ▼
6. Confidence Assessment     ─── harmonic mean → aggregate_confidence
       │
       ▼
7. Governance Evaluation     ─── GR-001..GR-011 → GovernanceDecision{PROCEED|ESCALATE|BLOCK}
       │
       ├─── BLOCK ──────────────────────────────────► OrchestrationResponse{BLOCK}
       │
       ├─── ESCALATE ──── approval workflow ────────► ApprovalRequest → await approval
       │
       └─── PROCEED ─── T0: issue token immediately ► OrchestrationResponse{PROCEED}
                         T1+: same as ESCALATE
       │
       ▼
OrchestrationResponse (single authoritative recommendation)
       │
       ▼
AuditEvent chain (GR-008 - every step recorded)
```

---

## 4. Service Inventory

| Service | Port | Responsibility |
|---------|------|---------------|
| eaap-orchestrator | 8000 | Central orchestration, EAAP-ARCH-003 pipeline |
| eaap-governance | 8001 | GR-001 to GR-011 evaluation |
| eaap-execution-gateway | 8002 | Sole infrastructure execution interface (GR-007) |
| eaap-audit | 8003 | Immutable audit trail (GR-008) |
| eaap-approval-workflow | 8004 | Persistent T1/T2/T3 approval queue |
| eaap-policy-engine | 8005 | Organisational policy evaluation |
| eaap-evidence-engine | 8006 | RAG/evidence retrieval |
| eaap-agents | 8010 | Bundled domain agent registry endpoint |
| postgres | 5432 | Persistent state store |
| nats | 4222 | Event bus |
| qdrant | 6333 | Vector store for RAG |
| vault | 8200 | Secrets management |
| prometheus | 9090 | Metrics |
| grafana | 3001 | Dashboards |

---

## 5. Deployment Models (EAAP-ARCH-006)

### Pattern 1: Containerised Microservices (Recommended)
Docker Compose for development; Kubernetes for production. All images self-contained.

### Pattern 2: Air-Gapped / Sovereign
- Local LLM via Ollama (replace Anthropic API)
- Local package mirrors (offline pip)
- Vault unsealed manually or via hardware HSM
- No internet egress required after initial image pull

### Pattern 3: VM-Based (Legacy/Restricted)
Single-host Docker Compose with all services on one VM. Suitable for restricted environments.

---

## 6. Confidence Thresholds

| Threshold | Value | Effect |
|-----------|-------|--------|
| Automated (T0) | ≥ 0.85 | No human approval required |
| Tier 1 (T1) | ≥ 0.70 | Single approver |
| Tier 2 (T2) | ≥ 0.55 | Dual approver |
| Hard Block | < 0.40 | BLOCK regardless of tier |
| Conditional Override | 0.40–0.85 | ESCALATE with appropriate tier |

---

## 7. Phase Delivery Plan

| Phase | Components | Status |
|-------|-----------|--------|
| 1 | Shared models, Governance Engine, Orchestration Pipeline, Execution Gateway, Domain Agent Base, Nutanix Agent, Audit stub, Docker environment, ADRs, Tests | **Complete** |
| 2 | Full agent set (12 domains), Policy Engine, Evidence Engine (RAG/Qdrant), PostgreSQL persistence, NATS delegation/response events, persistent approval workflow, ITSM write-back hooks | **Implemented** |
| 3 | React UI, Grafana dashboards, Kubernetes manifests, Vault integration boundary, mTLS-ready network/security posture | **Complete** |
| 4 | Production RBAC/auth enforcement, tenant-scoped API access, approval-tier authorization, Vault secret references, enforcing Kubernetes overlay, mTLS ingress scaffold | **Implemented** |
| 5 | Signed evidence provenance, SLO alerts, backup/restore runbooks, operational readiness checks, HA/assurance scaffolding | **Implemented** |
