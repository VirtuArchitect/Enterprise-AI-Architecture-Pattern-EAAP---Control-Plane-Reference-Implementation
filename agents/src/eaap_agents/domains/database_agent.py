"""Database Domain Agent - PostgreSQL, MySQL, Oracle, MSSQL, schema, replication."""

from __future__ import annotations

from typing import Any, Dict, List

from eaap_shared.enums import ApprovalTier, BlastRadius, DomainType, EvidenceClass
from eaap_shared.models import DomainRecommendation, EvidenceItem, OrchestrationRequest
from ..base_agent import DomainAgent


class DatabaseAgent(DomainAgent):

    @property
    def domain(self) -> DomainType:
        return DomainType.DATABASE

    @property
    def agent_version(self) -> str:
        return "1.0.0"

    async def _assess(self, request: OrchestrationRequest) -> Dict[str, Any]:
        intent = request.intent.lower()
        if any(k in intent for k in ["schema", "migration", "alter table", "ddl", "index", "column"]):
            op_type = "schema_operation"
            requires_write = True
            blast = BlastRadius.DOMAIN
        elif any(k in intent for k in ["replication", "replica", "standby", "failover", "ha", "patroni"]):
            op_type = "replication_operation"
            requires_write = any(k in intent for k in ["promote", "failover", "rebuild", "configure"])
            blast = BlastRadius.CROSS_DOMAIN if requires_write else BlastRadius.NONE
        elif any(k in intent for k in ["backup", "restore", "pg_dump", "mysqldump", "rman"]):
            op_type = "backup_restore_operation"
            requires_write = "restore" in intent
            blast = BlastRadius.DOMAIN if "restore" in intent else BlastRadius.NONE
        elif any(k in intent for k in ["vacuum", "analyse", "autovacuum", "statistics", "maintenance"]):
            op_type = "maintenance_operation"
            requires_write = True
            blast = BlastRadius.LOCAL
        elif any(k in intent for k in ["user", "role", "grant", "revoke", "privilege"]):
            op_type = "access_control_operation"
            requires_write = True
            blast = BlastRadius.LOCAL
        else:
            op_type = "assessment"
            requires_write = False
            blast = BlastRadius.NONE

        return {
            "op_type": op_type,
            "requires_write": requires_write,
            "blast": blast,
            "platform": "Enterprise Database",
            "assessment": f"Database {op_type} assessment for: {request.intent[:200]}",
            "considerations": [
                "Verify database backup is current and restorable",
                "Check active connections and transaction state before changes",
                "Confirm replication lag before maintenance operations",
                "Review table/index sizes to estimate migration duration",
                "Check tablespace/disk space before schema operations",
            ],
            "risks": [
                "Schema migrations may lock tables and block production reads/writes",
                "Replication failover may cause brief write unavailability",
                "Restore operations overwrite live data - ensure correct target",
            ],
        }

    def _classify_evidence(self, assessment: Dict[str, Any]) -> List[EvidenceItem]:
        return [
            EvidenceItem(
                evidence_class=EvidenceClass.VENDOR_SUPPORTED,
                source="PostgreSQL documentation (postgresql.org/docs) / MySQL reference manual",
                claim="Database operational procedures are fully documented by vendors.",
                confidence_contribution=0.92,
            ),
            EvidanceItem := EvidenceItem(
                evidence_class=EvidenceClass.FRAMEWORK_SUPPORTED,
                source="CIS PostgreSQL Benchmark / DISA Database STIG",
                claim="Database operational standards define pre-change backup verification requirements.",
                confidence_contribution=0.84,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.BEST_PRACTICE,
                source="Database change management best practices (OCA/DBA community)",
                claim="Transaction state and connection drain before schema migrations prevents data corruption.",
                confidence_contribution=0.78,
            ),
        ]

    def _classify_evidence(self, assessment: Dict[str, Any]) -> List[EvidenceItem]:
        return [
            EvidenceItem(
                evidence_class=EvidenceClass.VENDOR_SUPPORTED,
                source="PostgreSQL documentation (postgresql.org/docs) / MySQL reference manual",
                claim="Database operational procedures are fully documented by vendors.",
                confidence_contribution=0.92,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.FRAMEWORK_SUPPORTED,
                source="CIS PostgreSQL Benchmark / DISA Database STIG",
                claim="Database operational standards define pre-change backup verification requirements.",
                confidence_contribution=0.84,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.BEST_PRACTICE,
                source="Database change management best practices",
                claim="Transaction drain before schema migrations prevents data corruption.",
                confidence_contribution=0.78,
            ),
        ]

    def _build_recommendation(self, request, assessment, evidence, confidence):
        requires_write = assessment["requires_write"]
        op = assessment["op_type"]
        blast = assessment["blast"]
        tier = (
            ApprovalTier.TIER_3 if blast == BlastRadius.CROSS_DOMAIN else
            ApprovalTier.TIER_2 if op == "schema_operation" else
            ApprovalTier.TIER_1 if requires_write else
            ApprovalTier.TIER_0
        )
        rollback = [
            "1. Create database backup (pg_dump / mysqldump / RMAN) before changes",
            "2. Record current schema version",
            "3. Capture active connection count and replication lag",
            "4. Rollback: restore from backup or reverse migration script",
            "5. Verify replication health post-rollback",
            "6. Test application connectivity and query correctness",
        ] if requires_write else []

        return DomainRecommendation(
            domain=self.domain,
            correlation_id=request.correlation_id,
            recommendation=(
                f"[Database] {assessment['assessment']}\n\nConsiderations:\n"
                + "\n".join(f"  - {c}" for c in assessment["considerations"])
            ),
            rationale=f"Database assessment. Op: {op}. Write: {requires_write}. Blast: {blast.value}.",
            confidence_score=confidence,
            evidence=evidence,
            required_approval_tier=tier,
            blast_radius=blast,
            preconditions=assessment["considerations"],
            rollback_steps=rollback,
            contraindications=[
                "Do not run schema migrations without a tested rollback script",
                "Do not restore to a live production database without write lock confirmation",
                "Do not promote replica without confirming primary is unreachable",
            ],
        )
