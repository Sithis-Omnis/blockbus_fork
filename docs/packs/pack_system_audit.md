# BlockBus Pack System Audit

This document provides a verified map of the BlockBus pack system based on the repository state as of 2026-02-25.

## 1. Discovery Mechanism
- **Primary Mechanism**: Python entry points using the group blockbus.pack.
- **Implementation**: `src/blockbus/packs/discovery.py` (`discover_pack_manifests`).
- **Related Groups**:
  - blockbus.ops (Operators)
  - blockbus.tools (Tools)
  - blockbus.schemas (Schemas)
  - blockbus.ui (UI metadata)
- **Behavior**: Best-effort; failures in loading a manifest or an entry point are swallowed to ensure the core remains functional.

## 2. Identity / Reference Mechanism
- **Canonical Identity**: The distribution name (e.g., `blockbus-fs`) as reported by `importlib.metadata.dist.name`.
- **Reference Resolution**: `src/blockbus/packs/identity.py` (`canonical_key`). It can resolve:
  - Distribution names (`dist.name`)
  - Entrypoint names (`ep.name`)
  - Standalone pack IDs (from blockbus.pack manifests)
- **Allowlist**: Configured in `blockbus.toml` under `[plugins] allow = [...]`. It matches both entrypoint name and distribution name (`src/blockbus/utils.py`, `entrypoint_is_allowed`).
- **Lockfile**: Located at `.blockbus/plugins.lock.json`.
  - **Schema**: Versioned (v2) with a `plugins` dictionary keyed by canonical distribution name.
  - **Updater**: `src/blockbus/packs/lock.py` (`freeze_lock`, `normalize_lock`).
  - **Verifier**: `src/blockbus/packs/verify.py` compares installed dist versions and capabilities against the lockfile.

## 3. Registry / Aliases
- **Built-in Registry**: `src/blockbus/packs/registry.py`. Maps common names (e.g., `fs`, `http`) to pip specs.
- **Project-local Registry**: `.blockbus/registry.json`. Overrides built-ins.
- **Remote Sources**: `.blockbus/registry_sources.json`. Managed via `blockbus packs registry sources ...`.
- **Policy**: Remote fetches and non-standard pip specs (URLs, VCS) are **disabled by default** (`src/blockbus/packs/policy_config.py`).

## 4. Runtime Usage
- **Loading**: `src/blockbus/project.py` (`Project.load`) calls `load_entrypoints` for ops, tools, and schemas.
- **Gating**: The allowlist filters which entry points are actually loaded.
- **Capabilities**: Best-effort audit. `src/blockbus/packs/policy.py` (`CapabilityPolicy`) emits warnings (default) or blocks (strict) based on declared capabilities (`network`, `filesystem`, `subprocess`).
- **Provenance**: Tracked via `origin_context` during loading. `src/blockbus/packs/provenance.py` (`build_provenance_index`) provides a mapping from dist to its provided components.

## 5. Presentation (CLI + UI)
- **CLI**:
  - `blockbus packs list`: Shows installed packs, their pack IDs, manifests, and enabled status.
  - `blockbus packs provenance`: Shows detailed provenance mapping.
- **UI (Dev API)**:
  - **Endpoint**: `/api/dev/packs` (`src/blockbus/ui/dev_api.py`).
  - **Payload**: Returns a list of packs with `dist`, `enabled`, `version`, `homepage`, `capabilities`, `provides`, `pack_ids`, and `entrypoints_by_group`.
  - **Provenance**: The UI (`ui/src/App.tsx`) displays provenance based on the `origin` field in catalog items (ops, schemas), which is populated during project loading using the provenance mechanisms.
