# Contributing to EAAP Control Plane

Thank you for your interest in contributing. This document explains how to contribute effectively, with a focus on the highest-value contributions for Phase 2.

**Framework references:** EAAP-ARCH-001 v1.0 (Domain Agent Model), EAAP-ARCH-003 v1.0 (Orchestration Decision Model)

---

## Table of Contents

- [What We Need Most](#what-we-need-most)
- [Contributing a Domain Agent (Phase 2)](#contributing-a-domain-agent-phase-2)
- [Other Contribution Types](#other-contribution-types)
- [Development Setup](#development-setup)
- [Code Standards](#code-standards)
- [Pull Request Process](#pull-request-process)
- [Reporting Issues](#reporting-issues)

---

## What We Need Most

Phase 2 priority contributions, in order:

| Priority | Contribution | Description |
|----------|-------------|-------------|
| 🔴 High | Domain agents | Real implementations for the 11 stubbed domains |
| 🔴 High | Evidence Engine | RAG/Qdrant integration for EC-1/EC-2 evidence retrieval |
| 🟡 Medium | PostgreSQL persistence | Repository implementations for all services |
| 🟡 Medium | NATS async delegation | Replace synchronous domain calls with async event bus |
| 🟢 Normal | Tests | Integration and E2E test coverage |
| 🟢 Normal | Documentation | Runbooks, operator guides, deployment guides |

---

## Contributing a Domain Agent (Phase 2)

This is the most impactful contribution type. Each domain agent implements the EAAP-ARCH-001 Domain Agent Model — 6 mandatory structural components.

### The 6 Required Components (EAAP-ARCH-001)

Every domain agent **must** implement all six:

| Component | Method | Description |
|-----------|--------|-------------|
| IntentReceiver | `receive_intent()` | Parse and validate the orchestration request for this domain |
| EvidenceClassifier | `classify_evidence()` | Classify evidence items EC-1 to EC-5 with source attribution |
| ConfidenceEvaluator | `evaluate_confidence()` | Produce a calibrated confidence score (0.0–1.0) |
| Recommender | `recommend()` | Produce a single structured recommendation |
| ConflictReporter | `report_conflicts()` | Identify and report conflicts with other domain assessments |
| RollbackPlanner | `plan_rollback()` | Define concrete rollback steps before any execution |

### Step-by-Step: Adding a New Domain Agent

**1. Create your agent file**

```
agents/src/eaap_agents/domains/<domain>_agent.py
```

Copy the base structure from `base_agent.py` and implement all six components. The Nutanix agent (`nutanix_agent.py`) is the reference implementation.

**2. Implement `_assess()` with real logic**

The `_assess()` method is where the domain-specific AI reasoning lives. It must:
- Query real infrastructure APIs or a RAG evidence store (Phase 2)
- Classify every evidence item with an `EvidenceClass` (EC-1 through EC-5)
- Return a `DomainRecommendation` with a calibrated `confidence_score`
- Include concrete `rollback_steps` — not stubs
- Set an accurate `blast_radius` based on actual impact assessment

**3. Register the agent**

Add your agent to `agents/src/eaap_agents/registry.py`:

```python
from .domains.your_agent import YourDomainAgent

AGENT_REGISTRY = {
    DomainType.YOUR_DOMAIN: YourDomainAgent,
    # ...existing agents
}
```

**4. Declare capabilities**

Implement `capabilities()` to declare what your agent can and cannot assess. This enforces GR-010 (domain isolation) and GR-011 (accountability scoping):

```python
def capabilities(self) -> list[str]:
    return [
        "your-domain:assess-impact",
        "your-domain:capacity-planning",
        # be specific — do not over-declare
    ]
```

**5. Write tests**

Add tests to `agents/tests/test_<domain>_agent.py`. At minimum, test:
- A PROCEED path (high confidence, low blast radius)
- An ESCALATE path (medium confidence)
- A BLOCK path (evidence classification failure or missing rollback)
- Rollback plan is always populated

**6. Document the evidence sources**

Add a section to your agent's docstring listing the EC-1/EC-2 sources it uses (vendor docs, official APIs). Hallucinated evidence that cannot cite a source will fail GR-002 in governance evaluation.

### Evidence Classification Reference

| Class | Source type | Example |
|-------|-------------|---------|
| EC-1 | Vendor official documentation | Nutanix Portal, VMware KB |
| EC-2 | Vendor API response (live data) | Prism Central API, vCenter API |
| EC-3 | Certified best practice | Nutanix Best Practices Guide |
| EC-4 | Community/empirical | KB articles, field experience |
| EC-5 | Inferred/modelled | Calculated from EC-1–EC-4 data |

EC-1 and EC-2 produce the highest confidence contributions. EC-5 alone cannot sustain a PROCEED verdict.

---

## Other Contribution Types

### Bug Fixes

- Open an issue first for non-trivial fixes
- Reference the governing rule (GR-001 to GR-011) if the bug relates to governance behaviour
- Include a test that would have caught the bug

### Governance Rule Changes

Changes to GR-001 to GR-011 evaluation logic require:
- An ADR (Architecture Decision Record) in `docs/adr/`
- Sign-off from the framework maintainer ([@VirtuArchitect](https://github.com/VirtuArchitect))
- Updated tests in `governance/tests/`

Changes to governing rule logic are high-impact — they affect every request through the platform.

### Documentation

- Runbooks go in `docs/runbooks/`
- ADRs go in `docs/adr/` — follow the existing ADR format
- Deployment guides go in `docs/`

---

## Development Setup

```bash
# 1. Fork and clone
git clone https://github.com/YOUR_USERNAME/Enterprise-AI-Architecture-Pattern-EAAP---Control-Plane-Reference-Implementation.git
cd Enterprise-AI-Architecture-Pattern-EAAP---Control-Plane-Reference-Implementation
git submodule update --init

# 2. Create a virtual environment
python -m venv .venv
source .venv/bin/activate        # Linux/macOS
.venv\Scripts\Activate.ps1       # Windows PowerShell

# 3. Install all packages
make install

# 4. Verify everything works
make test   # should show 28 passed
make example
```

---

## Code Standards

- **Python 3.12+** required
- **Type hints** on all public methods — no `Any` unless unavoidable
- **Pydantic models** for all data structures — use `eaap_shared.models`
- **Structured logging** via `eaap_shared.logging.get_logger()` — no `print()`
- **No infrastructure credentials** in agent code — agents must never hold credentials (GR-007, T-009)
- **Linting:** `make lint` must pass before submitting a PR
- **Formatting:** `make format` to auto-format

---

## Pull Request Process

1. **Fork** the repo and create a branch: `feature/vmware-agent` or `fix/gr005-conflict-resolution`
2. **Write tests** — PRs without tests will not be merged for new agents or governance changes
3. **Run the full test suite:** `make test`
4. **Run lint:** `make lint`
5. **Open the PR** against `main` with a description that includes:
   - What EAAP document/rule this implements or fixes
   - Evidence sources used (for domain agents)
   - Test coverage summary
6. A maintainer will review within 7 days

### PR title format

```
feat(agents): VMware vSphere domain agent — EC-1/EC-2 evidence, EAAP-ARCH-001
fix(governance): GR-005 conflict resolution with multi-domain blast radius disagreement
docs(adr): ADR-011 — async NATS domain delegation pattern
```

---

## Reporting Issues

Use [GitHub Issues](https://github.com/VirtuArchitect/Enterprise-AI-Architecture-Pattern-EAAP---Control-Plane-Reference-Implementation/issues).

For **governance behaviour issues**, include:
- The orchestration request JSON
- The governance decision output
- Which governing rule (GR-001 to GR-011) you believe is incorrectly evaluated

For **security issues**, do not open a public issue — email [research@johngoulden.de](mailto:research@johngoulden.de) directly.

---

## Questions

Open a [GitHub Discussion](https://github.com/VirtuArchitect/Enterprise-AI-Architecture-Pattern-EAAP---Control-Plane-Reference-Implementation/discussions) or email [research@johngoulden.de](mailto:research@johngoulden.de).
