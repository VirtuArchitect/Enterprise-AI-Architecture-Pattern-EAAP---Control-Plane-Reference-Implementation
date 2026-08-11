"""Kubernetes Domain Agent - K8s, Helm, deployments, namespaces, RBAC, operators."""

from __future__ import annotations

from typing import Any, Dict, List

from eaap_shared.enums import ApprovalTier, BlastRadius, DomainType, EvidenceClass
from eaap_shared.models import DomainRecommendation, EvidenceItem, OrchestrationRequest

from ..base_agent import DomainAgent


class KubernetesAgent(DomainAgent):

    @property
    def domain(self) -> DomainType:
        return DomainType.KUBERNETES

    @property
    def agent_version(self) -> str:
        return "1.0.0"

    async def _assess(self, request: OrchestrationRequest) -> Dict[str, Any]:
        intent = request.intent.lower()
        if any(k in intent for k in ["upgrade", "version", "control plane", "api server", "etcd"]):
            op_type = "cluster_upgrade"
            requires_write = True
            blast = BlastRadius.PLATFORM
        elif any(k in intent for k in ["deploy", "deployment", "rollout", "helm", "chart", "release"]):
            op_type = "workload_deployment"
            requires_write = True
            blast = BlastRadius.LOCAL
        elif any(k in intent for k in ["namespace", "quota", "limit range", "resource"]):
            op_type = "namespace_operation"
            requires_write = any(k in intent for k in ["create", "delete", "modify"])
            blast = BlastRadius.DOMAIN if requires_write else BlastRadius.NONE
        elif any(k in intent for k in ["node", "drain", "cordon", "taint", "label"]):
            op_type = "node_operation"
            requires_write = True
            blast = BlastRadius.DOMAIN
        elif any(k in intent for k in ["rbac", "clusterrole", "rolebinding", "serviceaccount"]):
            op_type = "rbac_operation"
            requires_write = True
            blast = BlastRadius.CROSS_DOMAIN
        elif any(k in intent for k in ["pv", "pvc", "persistent volume", "storage class"]):
            op_type = "storage_operation"
            requires_write = any(k in intent for k in ["create", "delete", "resize", "bind"])
            blast = BlastRadius.LOCAL if requires_write else BlastRadius.NONE
        else:
            op_type = "assessment"
            requires_write = False
            blast = BlastRadius.NONE

        return {
            "op_type": op_type,
            "requires_write": requires_write,
            "blast": blast,
            "platform": "Kubernetes",
            "assessment": f"Kubernetes {op_type} assessment for: {request.intent[:200]}",
            "considerations": [
                "Verify cluster health: kubectl get nodes, kubectl get componentstatuses",
                "Check PodDisruptionBudgets before node operations",
                "Review HPA/VPA configuration before scaling changes",
                "Confirm etcd backup before cluster-level changes",
                "Verify Helm release state before upgrades",
            ],
            "risks": [
                "Control plane upgrades may cause brief API unavailability",
                "Node drain may evict pods without PDB protection",
                "Namespace deletion is irreversible and removes all resources",
            ],
        }

    def _classify_evidence(self, assessment: Dict[str, Any]) -> List[EvidenceItem]:
        return [
            EvidenceItem(
                evidence_class=EvidenceClass.VENDOR_SUPPORTED,
                source="Kubernetes documentation (kubernetes.io/docs)",
                claim="Kubernetes operational procedures are fully documented at kubernetes.io.",
                confidence_contribution=0.92,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.FRAMEWORK_SUPPORTED,
                source="CIS Kubernetes Benchmark / NSA Kubernetes Hardening Guide",
                claim="CIS and NSA define pre-operation health check requirements for Kubernetes.",
                confidence_contribution=0.87,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.BEST_PRACTICE,
                source="Kubernetes SIG documentation and community best practices",
                claim="etcd backup before cluster-level changes is a Kubernetes community best practice.",
                confidence_contribution=0.80,
            ),
        ]

    def _build_recommendation(self, request, assessment, evidence, confidence):
        requires_write = assessment["requires_write"]
        op = assessment["op_type"]
        blast = assessment["blast"]
        tier = (
            ApprovalTier.TIER_3 if blast in (BlastRadius.PLATFORM, BlastRadius.CROSS_DOMAIN) else
            ApprovalTier.TIER_2 if blast == BlastRadius.DOMAIN else
            ApprovalTier.TIER_1 if requires_write else
            ApprovalTier.TIER_0
        )
        rollback = [
            "1. Backup etcd: etcdctl snapshot save /backup/etcd-$(date +%s).db",
            "2. Export all namespace resources: kubectl get all -A -o yaml > k8s-backup.yaml",
            "3. Record Helm release versions: helm list -A",
            "4. Rollback workloads: kubectl rollout undo deployment/<name>",
            "5. Rollback Helm: helm rollback <release> <revision>",
            "6. Restore etcd from snapshot if cluster-level rollback required",
        ] if requires_write else []

        return DomainRecommendation(
            domain=self.domain,
            correlation_id=request.correlation_id,
            recommendation=(
                f"[Kubernetes] {assessment['assessment']}\n\nConsiderations:\n"
                + "\n".join(f"  - {c}" for c in assessment["considerations"])
            ),
            rationale=f"Kubernetes assessment. Op: {op}. Write: {requires_write}. Blast: {blast.value}.",
            confidence_score=confidence,
            evidence=evidence,
            required_approval_tier=tier,
            blast_radius=blast,
            preconditions=assessment["considerations"],
            rollback_steps=rollback,
            contraindications=[
                "Do not upgrade control plane without etcd backup confirmed",
                "Do not delete namespaces without confirming no production workloads remain",
                "Do not drain all nodes simultaneously - maintain quorum",
            ],
        )
