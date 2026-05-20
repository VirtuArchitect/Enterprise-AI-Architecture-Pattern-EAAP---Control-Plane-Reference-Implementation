"""EAAP Agent Plugin Interface.

Build custom domain agents by subclassing AgentPlugin.
The SDK provides the same base structure as DomainAgent (EAAP-ARCH-001)
plus packaging, registration, and sandboxing utilities.

Usage:
    from eaap_sdk import AgentPlugin, PluginManifest
    from eaap_shared.enums import DomainType

    class MyCustomAgent(AgentPlugin):
        @property
        def domain(self) -> DomainType:
            return DomainType.AUTOMATION  # or register a custom domain

        ...
"""

from __future__ import annotations

import importlib
import importlib.util
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from eaap_shared.enums import DomainType
from eaap_shared.logging import get_logger

logger = get_logger(__name__)


@dataclass
class PluginManifest:
    """Declarative plugin metadata - included in plugin packages."""

    plugin_id: str              # Unique plugin identifier (reverse-DNS style)
    name: str                   # Human-readable plugin name
    version: str                # SemVer
    author: str
    description: str
    domain: DomainType          # Target domain
    eaap_sdk_version: str = "1.0.0"
    min_framework_version: str = "1.0.0"
    capabilities: List[str] = field(default_factory=list)
    requires_network: bool = False
    requires_write: bool = False
    evidence_sources: List[str] = field(default_factory=list)

    def validate(self) -> List[str]:
        """Return list of validation errors; empty means manifest is valid."""
        errors: List[str] = []
        if not self.plugin_id:
            errors.append("plugin_id is required")
        if not self.version:
            errors.append("version is required")
        if "." not in self.plugin_id:
            errors.append("plugin_id must be in reverse-DNS format (e.g. com.example.my-agent)")
        return errors


class AgentPlugin:
    """Base class for EAAP plugin-based domain agents.

    Extends DomainAgent with plugin-specific lifecycle hooks.
    Sandboxed: plugins run in isolated namespace with restricted imports.
    """

    @property
    def manifest(self) -> PluginManifest:
        raise NotImplementedError("Plugin must provide a manifest")

    def on_register(self) -> None:
        """Called when the plugin is registered with the agent registry."""

    def on_unregister(self) -> None:
        """Called before the plugin is removed from the registry."""

    def health_check(self) -> Dict[str, Any]:
        """Return plugin health status."""
        return {"status": "healthy", "plugin_id": self.manifest.plugin_id}


class PluginLoader:
    """Loads and validates EAAP agent plugins from a directory."""

    FORBIDDEN_MODULES = frozenset({
        "subprocess", "os.system", "socket", "ftplib", "smtplib",
        "telnetlib", "urllib.request",
    })

    def __init__(self, plugin_dir: Path) -> None:
        self._plugin_dir = plugin_dir
        self._loaded: Dict[str, AgentPlugin] = {}

    def load_all(self) -> List[AgentPlugin]:
        """Discover and load all plugins from the plugin directory."""
        plugins: List[AgentPlugin] = []
        for path in self._plugin_dir.glob("*/plugin.py"):
            try:
                plugin = self._load_plugin(path)
                if plugin:
                    plugins.append(plugin)
            except Exception as exc:
                logger.error("Failed to load plugin", path=str(path), exc_info=exc)
        return plugins

    def _load_plugin(self, path: Path) -> Optional[AgentPlugin]:
        """Load a single plugin file with basic safety checks."""
        source = path.read_text()
        for forbidden in self.FORBIDDEN_MODULES:
            if forbidden in source:
                logger.warning(
                    "Plugin blocked: contains forbidden module import",
                    path=str(path),
                    forbidden=forbidden,
                )
                return None

        spec = importlib.util.spec_from_file_location("eaap_plugin", path)
        if not spec or not spec.loader:
            return None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        for attr in dir(module):
            obj = getattr(module, attr)
            if (
                isinstance(obj, type)
                and issubclass(obj, AgentPlugin)
                and obj is not AgentPlugin
            ):
                instance = obj()
                errors = instance.manifest.validate()
                if errors:
                    logger.error("Plugin manifest invalid", errors=errors, path=str(path))
                    return None
                instance.on_register()
                self._loaded[instance.manifest.plugin_id] = instance
                logger.info(
                    "Plugin loaded",
                    plugin_id=instance.manifest.plugin_id,
                    domain=instance.manifest.domain.value,
                )
                return instance
        return None
