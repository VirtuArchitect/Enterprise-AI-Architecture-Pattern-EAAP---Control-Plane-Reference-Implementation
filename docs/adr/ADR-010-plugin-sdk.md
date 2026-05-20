# ADR-010: File-Based Plugin System with Import Sandboxing

**Status:** Accepted  
**Date:** 2026-05-16  

---

## Decision

Implement a file-based plugin system where custom domain agents are discovered from a `plugins/` directory. Source-level sandboxing blocks known dangerous module imports.

## Rationale

- No plugin registry service needed — reduces operational complexity
- File-based discovery is air-gapped friendly (no package registry required)
- PluginManifest provides structured metadata for capability discovery
- Source-level import blocking prevents the most obvious abuse vectors (subprocess, socket, etc.)
- DomainAgent base class enforces EAAP-ARCH-001 structural compliance on all plugins

## Sandboxing Scope

Phase 4 sandboxing:
- **Source-level**: block `subprocess`, `os.system`, `socket` imports at load time
- **Process-level**: run plugin agents in isolated subprocesses (Phase 4)
- **Network-level**: plugin containers have no network egress by default (NetworkPolicy)
- **Filesystem**: read-only mount for plugin code; no write access to host

## Consequences

- Plugins must subclass both `DomainAgent` and `AgentPlugin`
- Plugin manifests are validated before registration
- Invalid or dangerous plugins are logged and skipped — they do not fail the platform
- The `FORBIDDEN_MODULES` list in `PluginLoader` must be maintained as new attack vectors emerge
