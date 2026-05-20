"""Domain Agent Registry - discovers and routes to registered domain agents."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Type

from eaap_shared.enums import DomainType
from eaap_shared.logging import get_logger
from eaap_shared.models import DomainRecommendation, OrchestrationRequest

from .base_agent import DomainAgent
from .domains.automation_agent import AutomationAgent
from .domains.commvault_agent import CommvaultAgent
from .domains.database_agent import DatabaseAgent
from .domains.identity_agent import IdentityAgent
from .domains.kubernetes_agent import KubernetesAgent
from .domains.netapp_agent import NetAppAgent
from .domains.network_agent import NetworkAgent
from .domains.nutanix_agent import NutanixAgent
from .domains.rhel_agent import RHELAgent
from .domains.security_agent import SecurityAgent
from .domains.vmware_agent import VMwareAgent
from .domains.windows_agent import WindowsAgent

logger = get_logger(__name__)

_DEFAULT_AGENTS: Dict[DomainType, Type[DomainAgent]] = {
    DomainType.NUTANIX: NutanixAgent,
    DomainType.VMWARE: VMwareAgent,
    DomainType.NETAPP: NetAppAgent,
    DomainType.COMMVAULT: CommvaultAgent,
    DomainType.WINDOWS: WindowsAgent,
    DomainType.RHEL: RHELAgent,
    DomainType.NETWORK: NetworkAgent,
    DomainType.SECURITY: SecurityAgent,
    DomainType.IDENTITY: IdentityAgent,
    DomainType.DATABASE: DatabaseAgent,
    DomainType.KUBERNETES: KubernetesAgent,
    DomainType.AUTOMATION: AutomationAgent,
}


class AgentRegistry:
    """Registry of active domain agents.

    Enforces domain isolation per GR-010 - each domain has exactly one agent.
    """

    def __init__(
        self, agent_classes: Optional[Dict[DomainType, Type[DomainAgent]]] = None
    ) -> None:
        self._agents: Dict[DomainType, DomainAgent] = {}
        classes = agent_classes or _DEFAULT_AGENTS
        for domain, cls in classes.items():
            self._agents[domain] = cls()
            logger.info("Domain agent registered", domain=domain.value, agent=cls.__name__)

    def register(self, agent: DomainAgent) -> None:
        """Register a domain agent. Replaces existing registration for the domain."""
        if agent.domain in self._agents:
            logger.warning(
                "Replacing existing agent registration",
                domain=agent.domain.value,
                old=type(self._agents[agent.domain]).__name__,
                new=type(agent).__name__,
            )
        self._agents[agent.domain] = agent

    def get(self, domain: DomainType) -> Optional[DomainAgent]:
        return self._agents.get(domain)

    def available_domains(self) -> List[DomainType]:
        return list(self._agents.keys())

    async def delegate(
        self,
        request: OrchestrationRequest,
        domains: List[DomainType],
    ) -> List[DomainRecommendation]:
        """Delegate request to each specified domain agent and collect results.

        Domains without a registered agent produce a stub recommendation.
        """
        recommendations: List[DomainRecommendation] = []

        for domain in domains:
            agent = self._agents.get(domain)
            if agent:
                try:
                    rec = await agent.receive(request)
                    recommendations.append(rec)
                except Exception as exc:
                    logger.error(
                        "Domain agent failed",
                        domain=domain.value,
                        exc_info=exc,
                    )
            else:
                logger.warning("No agent registered for domain", domain=domain.value)

        return recommendations

    def capabilities(self) -> List[Dict[str, Any]]:
        return [agent.capabilities() for agent in self._agents.values()]
