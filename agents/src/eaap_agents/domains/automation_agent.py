"""Automation Domain Agent - Ansible, Terraform, CI/CD pipelines, IaC."""

from __future__ import annotations

from typing import Any, Dict, List

from eaap_shared.enums import ApprovalTier, BlastRadius, DomainType, EvidenceClass
from eaap_shared.models import DomainRecommendation, EvidenceItem, OrchestrationRequest
from ..base_agent import DomainAgent


class AutomationAgent(DomainAgent):

    @property
    def domain(self) -> DomainType:
        return DomainType.AUTOMATION

    @property
    def agent_version(self) -> str:
        return "1.0.0"

    async def _assess(self, request: OrchestrationRequest) -> Dict[str, Any]:
        intent = request.intent.lower()
        if any(k in intent for k in ["terraform", "tf", "infrastructure as code", "iac", "state"]):
            op_type = "terraform_operation"
            requires_write = any(k in intent for k in ["apply", "destroy", "import", "taint"])
            blast = BlastRadius.CROSS_DOMAIN if requires_write else BlastRadius.NONE
            is_destructive = "destroy" in intent
        elif any(k in intent for k in ["ansible", "playbook", "role", "task", "inventory"]):
            op_type = "ansible_operation"
            requires_write = any(k in intent for k in ["run", "apply", "execute", "deploy"])
            blast = BlastRadius.DOMAIN if requires_write else BlastRadius.NONE
            is_destructive = False
        elif any(k in intent for k in ["pipeline", "ci/cd", "cicd", "jenkins", "gitlab ci", "github actions"]):
            op_type = "pipeline_operation"
            requires_write = any(k in intent for k in ["trigger", "run", "deploy", "modify", "disable"])
            blast = BlastRadius.LOCAL if requires_write else BlastRadius.NONE
            is_destructive = False
        elif any(k in intent for k in ["cron", "schedule", "job", "automation"]):
            op_type = "scheduled_job_operation"
            requires_write = any(k in intent for k in ["create", "modify", "delete", "disable"])
            blast = BlastRadius.LOCAL if requires_write else BlastRadius.NONE
            is_destructive = False
        else:
            op_type = "assessment"
            requires_write = False
            blast = BlastRadius.NONE
            is_destructive = False

        return {
            "op_type": op_type,
            "requires_write": requires_write,
            "blast": blast,
            "is_destructive": is_destructive,
            "platform": "Infrastructure Automation",
            "assessment": f"Automation {op_type} assessment for: {request.intent[:200]}",
            "considerations": [
                "Verify Terraform state lock is available",
                "Confirm Ansible inventory accuracy before playbook execution",
                "Review dry-run / plan output before apply",
                "Check pipeline dependency chain before triggering",
                "Verify automation credentials have minimum required permissions",
            ],
            "risks": [
                "Terraform destroy is irreversible for non-stateful resources",
                "Ansible playbooks with gather_facts may expose credentials in logs",
                "Pipeline triggers may cascade to dependent deployment stages",
            ],
        }

    def _classify_evidence(self, assessment: Dict[str, Any]) -> List[EvidenceItem]:
        return [
            EvidenceItem(
                evidence_class=EvidenceClass.VENDOR_SUPPORTED,
                source="HashiCorp Terraform documentation / Ansible documentation (docs.ansible.com)",
                claim="Automation tool operations are fully documented by their respective vendors.",
                confidence_contribution=0.90,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.FRAMEWORK_SUPPORTED,
                source="DevSecOps framework standards (CNCF, DORA)",
                claim="Dry-run validation before IaC apply is a DORA elite performer practice.",
                confidence_contribution=0.82,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.BEST_PRACTICE,
                source="GitOps principles and IaC change management practices",
                claim="State lock verification before Terraform operations prevents concurrent state corruption.",
                confidence_contribution=0.76,
            ),
        ]

    def _build_recommendation(self, request, assessment, evidence, confidence):
        requires_write = assessment["requires_write"]
        op = assessment["op_type"]
        blast = assessment["blast"]
        is_destructive = assessment["is_destructive"]
        tier = (
            ApprovalTier.TIER_3 if is_destructive else
            ApprovalTier.TIER_2 if blast == BlastRadius.CROSS_DOMAIN else
            ApprovalTier.TIER_1 if requires_write else
            ApprovalTier.TIER_0
        )
        rollback = [
            "1. Run terraform plan / ansible --check before apply",
            "2. Backup Terraform state: terraform state pull > backup.tfstate",
            "3. Tag all resources with change correlation ID",
            "4. Rollback: terraform apply previous state or ansible rollback playbook",
            "5. Verify all resources reach expected state post-rollback",
            "6. Unlock Terraform state if abandoned: terraform force-unlock",
        ] if requires_write else []

        return DomainRecommendation(
            domain=self.domain,
            correlation_id=request.correlation_id,
            recommendation=(
                f"[Automation] {assessment['assessment']}\n"
                + (f"WARNING: Destructive operation detected.\n" if is_destructive else "")
                + "\nConsiderations:\n"
                + "\n".join(f"  - {c}" for c in assessment["considerations"])
            ),
            rationale=f"Automation assessment. Op: {op}. Write: {requires_write}. Destructive: {is_destructive}.",
            confidence_score=confidence,
            evidence=evidence,
            required_approval_tier=tier,
            blast_radius=blast,
            preconditions=assessment["considerations"],
            rollback_steps=rollback,
            contraindications=[
                "Do not run terraform destroy without explicit T3 approval and blast radius assessment",
                "Do not run Ansible playbooks with --become on production without change window",
                "Do not trigger deployment pipelines outside of approved change windows",
            ],
        )
