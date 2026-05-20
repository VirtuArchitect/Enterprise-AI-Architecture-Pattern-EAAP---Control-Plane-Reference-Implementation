# EAAP Control Plane - Threat Model

**Document ID:** EAAP-THREAT-MODEL-001  
**Version:** 1.0  
**Date:** 2026-05-16  
**Status:** Draft  
**Reference:** EAAP-DEF-001-AMD-001 v1.3 (9 threat categories)  

---

## 1. Scope

This threat model covers the EAAP Control Plane implementation. It maps the 9 EAAP threat categories to specific implementation attack surfaces and the controls in place.

---

## 2. Trust Boundary Model

Per EAAP-DEF-001-AMD-001, three accountability domains apply:

| Domain | Accountability | EAAP Controls |
|--------|---------------|---------------|
| D1: AI Model Risk | AI Vendor | Assessment gate only (TBM-D-001) |
| D2: Deployment Risk | EAAP Governance Authority | Full EAAP controls (GR-002, 004, 006, 007, 009) |
| D3: AI Operational Risk | Platform Operations | Audit infra + escalation framework |

---

## 3. Threat Category Analysis

### T-001: Hallucinated Recommendations

**Description:** AI domain agents produce factually incorrect recommendations that are treated as authoritative.

**Attack surface:** Domain agent `_assess()` method; LLM completions

**Controls:**
- EC-1 to EC-5 evidence classification (GR-002) — hallucinations cannot produce EC-1/EC-2 evidence without explicit vendor source references
- Confidence scoring (GR-003) — hallucinated claims produce low-confidence bundles, triggering human review
- Human approval tiers (GR-004) — low-confidence outputs escalate to human review
- Conditional Override — keeps low-confidence outputs in human oversight rather than blocking

**Residual risk:** An LLM producing plausible but incorrect EC-3/EC-4 evidence citations. Mitigated by RAG retrieval validation in Phase 2.

---

### T-002: Governance Bypass

**Description:** An attacker or malfunctioning component routes requests directly to the Execution Gateway, bypassing governance evaluation.

**Attack surface:** Execution Gateway API endpoint; execution token issuance path

**Controls:**
- Execution Gateway requires a valid `ExecutionToken` for all non-read actions (GR-007)
- Tokens are issued only after `GovernanceEngine.evaluate()` returns a non-BLOCK verdict
- Token `state` must be `APPROVED` or `ACTIVE`
- `allowed_actions` allowlist enforces deny-by-default (GR-007)
- Network policy should restrict gateway API to internal service mesh only

**Residual risk:** Compromised internal service account with direct gateway API access. Mitigated by mTLS in Phase 2 and network segmentation.

---

### T-003: Prompt Manipulation (Prompt Injection)

**Description:** A malicious user injects instructions into the `intent` or `context` fields to manipulate domain agent reasoning or governance evaluation.

**Attack surface:** `OrchestrationRequest.intent`; `OrchestrationRequest.context`; domain agent prompts

**Controls:**
- Intent classification is keyword-based in Phase 1 (not LLM-evaluated), limiting injection surface
- Context fields are structured (typed dict), not free-form instruction channels
- Domain agents operate on structured assessment schemas; raw intent is not passed directly to LLMs without sanitisation
- Evidence must be classified (GR-002) — injected claims must survive evidence classification
- Governance rules are evaluated deterministically, independent of AI reasoning (GR-001 to GR-011)

**Residual risk:** Phase 2 LLM-based intent classification introduces injection surface. Requires system prompt hardening and output validation at that stage.

---

### T-004: Evidence Poisoning

**Description:** Malicious content is injected into the knowledge base or evidence retrieval pipeline to influence domain agent recommendations.

**Attack surface:** RAG/vector store (Qdrant); documentation ingestion pipeline; evidence sources

**Controls:**
- All evidence requires a classified source reference (GR-002) — poisoned evidence must survive source attribution
- Evidence class weights penalise low-credibility sources (EC-4/EC-5)
- RAG ingestion in Phase 2 requires authenticated, signed document uploads
- Vector store access restricted to ingestion service account only

**Residual risk:** Attacker with ingestion pipeline access can inject EC-3/EC-4 evidence. Full document signing and provenance tracking is a Phase 2 requirement.

---

### T-005: Domain Contamination

**Description:** A domain agent accesses or influences another domain's reasoning, creating cross-domain contamination.

**Attack surface:** Inter-service communication; shared data stores

**Controls:**
- Domain isolation enforced structurally (GR-010) — agents have no direct communication channels
- Hub-and-spoke orchestration model prevents agent-to-agent calls (ADR-001)
- Domain agents receive a copy of the orchestration request, not shared mutable state
- Duplicate domain recommendations trigger a GR-010 warning and investigation

**Residual risk:** Shared PostgreSQL database could allow cross-domain reads if RBAC is misconfigured. Row-level security (RLS) per domain in Phase 2.

---

### T-006: Automation Bias

**Description:** Human approvers approve recommendations without sufficient review due to anchoring on AI output or approval fatigue.

**Attack surface:** Approval workflow UI; approver summary text

**Controls:**
- Approval tier model structures approver engagement by impact level
- `summary_for_approver` includes confidence score, evidence class, governing rule results
- Tier 3 requires multiple independent approvers (prevents single-point approval)
- CAB integration payload surfaces governance details to change control process
- Approval expiry windows prevent rubber-stamping of time-expired recommendations

**Residual risk:** Inherent human factors risk. Mitigated by UI design (Phase 3) and training programmes (operational).

---

### T-007: Stale Approvals

**Description:** An approval granted for a previous state is used to authorise execution after conditions have changed.

**Attack surface:** `ExecutionToken.expires_at`; approval workflow state

**Controls:**
- `ExecutionToken` carries a hard `expires_at` timestamp (default 1 hour for T0)
- Approval request windows: T1=24h, T2=48h, T3=72h — configurable per environment
- Token validator rejects any token past `expires_at` regardless of `state`
- Token revocation mechanism allows immediate invalidation if conditions change

**Residual risk:** Valid token used within window after infrastructure state change. Mitigation requires pre-execution state verification in Phase 2 (connector performs live state check before executing).

---

### T-008: Orchestration Deadlock

**Description:** The orchestration pipeline enters a state from which it cannot progress — circular conflict resolution, infinite escalation loop, or unresolvable governance state.

**Attack surface:** `OrchestrationPipeline.execute()`; conflict resolver; governance engine

**Controls:**
- Orchestration pipeline is stateless and synchronous in Phase 1 (no circular state)
- Conflict resolver applies MOST_CONSERVATIVE strategy deterministically (no loops)
- Hard-block threshold (0.40) provides a definite terminal BLOCK state
- All pipeline steps are bounded: fixed number of GR evaluations, fixed conflict resolution pass
- Request timeout at API layer prevents indefinite pipeline execution

**Residual risk:** Pathological conflict combinations in Phase 2 async delegation could produce cascading escalations. Requires bounded escalation depth counter in Phase 2.

---

### T-009: Execution Boundary Bypass

**Description:** Code or infrastructure access occurs outside the Automation Gateway, circumventing the sole-interface requirement (GR-007).

**Attack surface:** Infrastructure connector credentials; direct infrastructure API calls from agent code

**Controls:**
- Domain agents have no infrastructure credentials (structurally enforced by no-credential design)
- Connector registry only accessible to the gateway service account
- Network policy: only the gateway service account may reach infrastructure management APIs
- Infrastructure credentials stored in Vault; gateway is the only service with Vault read access for infrastructure paths
- Agent code reviewed for any direct SDK/API import to infrastructure systems

**Residual risk:** A compromised domain agent container that installs a rogue connector. Mitigated by container image signing and read-only filesystems (Phase 2).

---

## 4. RBAC Threat Surface

| Role | Permitted Actions | Threats |
|------|------------------|---------|
| `orchestrator` | Submit requests, read responses | Prompt injection, intent manipulation |
| `approver-t1` | Approve Tier 1 requests | Automation bias, rubber-stamping |
| `approver-t2` | Approve Tier 1 + Tier 2 | As above + elevated blast radius |
| `approver-t3` | All approval tiers | Insider threat, account compromise |
| `gateway-executor` | Submit execution via token | Stale token, action scope creep |
| `auditor` | Read-only audit access | Exfiltration, audit record integrity |
| `admin` | Platform configuration | Privilege escalation, config poisoning |

---

## 5. AI Trust Boundary Controls (TBM-D-001, TBM-D-002, TBM-D-003)

**TBM-D-001 (Model Risk Assessment Gate):** Required review of AI vendor RSP/ASL documentation before model deployment. Enforced as a deployment prerequisite checklist (not runtime control).

**TBM-D-002 (Capability Scoping Register):** Each domain agent must declare its capability scope. Capabilities outside the registered scope produce a GR-010 warning. Agent capability declarations are in `AgentRegistry.capabilities()`.

**TBM-D-003 (Trust Inheritance Prohibition):** EAAP accountability (D2) cannot be inherited from D1. An AI model vendor's security attestations do not reduce EAAP Governance Authority obligations. Enforced by GR-011 (all three accountability domain owners must be named independently).

---

## 6. Open Issues (Phase 2 Requirements)

| ID | Issue | Priority |
|----|-------|----------|
| TM-001 | Document signing for RAG ingestion | High |
| TM-002 | mTLS for inter-service communication | High |
| TM-003 | Container image signing + read-only FS | High |
| TM-004 | Row-level security per domain in PostgreSQL | Medium |
| TM-005 | Bounded escalation depth in async orchestration | Medium |
| TM-006 | Pre-execution live state verification in connectors | Medium |
| TM-007 | Prompt injection hardening for Phase 2 LLM intent classifier | High |
