"""Instruction profile loader for EAAP domain agents.

The source prompt files remain outside the repository. Agents attach metadata
about the loaded profile to recommendations so governance can prove which
domain instruction set was in force without echoing the full prompt text.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from eaap_shared.enums import DomainType

_DEFAULT_FILENAMES: dict[DomainType, str] = {
    DomainType.NUTANIX: "Nutanix Design & Operations Assistant.txt",
    DomainType.VMWARE: "vSphere Design & Operations Assistant.txt",
    DomainType.NETAPP: "NetApp Design & Operations Assistant.txt",
    DomainType.COMMVAULT: "Commvault Design & Operations Assistant.txt",
    DomainType.WINDOWS: "Windows Server Design & Operations Assistant.txt",
    DomainType.RHEL: "RHEL Design & Operations Assistant.txt",
    DomainType.NETWORK: "Network Design & Operations Assistant.txt",
    DomainType.SECURITY: "Enterprise Cyber Sentry.txt",
    DomainType.IDENTITY: "Compliance Control Mapper.txt",
    DomainType.DATABASE: "Database Design & Operations Assistant.txt",
    DomainType.KUBERNETES: "Kubernetes Design Assistant.txt",
    DomainType.AUTOMATION: "Ansible Design Assistant.txt",
}


@dataclass(frozen=True)
class InstructionProfile:
    """Loaded domain instruction profile metadata."""

    domain: DomainType
    filename: str
    loaded: bool
    sha256: str | None = None
    size_bytes: int = 0
    first_heading: str | None = None

    def as_metadata(self) -> dict[str, Any]:
        return {
            "domain": self.domain.value,
            "filename": self.filename,
            "loaded": self.loaded,
            "sha256": self.sha256,
            "size_bytes": self.size_bytes,
            "first_heading": self.first_heading,
        }


class InstructionCatalog:
    """Loads prompt files from the configured instruction directory."""

    def __init__(self, instruction_dir: str | None = None) -> None:
        configured = instruction_dir or os.getenv("EAAP_AGENT_INSTRUCTION_DIR", "")
        self._instruction_dir = Path(configured) if configured else None

    @property
    def instruction_dir(self) -> str | None:
        return str(self._instruction_dir) if self._instruction_dir else None

    def profile_for(self, domain: DomainType) -> InstructionProfile:
        filename = _DEFAULT_FILENAMES.get(domain, f"{domain.value}.txt")
        if self._instruction_dir is None:
            return InstructionProfile(domain=domain, filename=filename, loaded=False)

        path = self._instruction_dir / filename
        if not path.exists():
            return InstructionProfile(domain=domain, filename=filename, loaded=False)

        data = path.read_bytes()
        text = data.decode("utf-8", errors="replace")
        first_heading = next(
            (line.strip("# ").strip() for line in text.splitlines() if line.strip()),
            None,
        )
        return InstructionProfile(
            domain=domain,
            filename=filename,
            loaded=True,
            sha256=hashlib.sha256(data).hexdigest(),
            size_bytes=len(data),
            first_heading=first_heading,
        )

    def manifest(self) -> list[dict[str, Any]]:
        return [
            self.profile_for(domain).as_metadata()
            for domain in sorted(_DEFAULT_FILENAMES, key=lambda item: item.value)
        ]
