# BlockBus Pack System Invariants

These invariants define the stable behavior of the pack system.

## 1. Discovery Invariants
- **Source of Truth**: Python entry points using the group blockbus.pack for manifests.
- **Independence**: Discovery must not depend on an active project configuration.
- **Fail-Safe**: Errors in loading one pack must not prevent others from loading.

## 2. Canonical Identity Rules
- **Canonical Key**: The distribution name (`importlib.metadata.dist.name`) is the preferred stable identifier.
- **Fallback**: The entrypoint name (`ep.name`) is used as a fallback pack ID.
- **Resolution**: `canonical_key(token)` must resolve both dist name and pack ID to the canonical distribution name when possible.

## 3. Allowlist Rules
- **Mode**: The allowlist is active if `plugins.allow` is a non-empty list.
- **Matching**: `entrypoint_is_allowed(ep, allow)` must return `True` if the `ep.name` **or** the `ep.dist.name` matches any token in the allowlist.

## 4. Lockfile Rules
- **Location**: The lockfile is always at `.blockbus/plugins.lock.json`.
- **Primary Key**: The lockfile must use the canonical distribution name as the primary key for plugins.
- **Schema**: Must include `version`, `id` (canonical), `dist`, `pack_ids`, and `entrypoints`.

## 5. Registry / Alias Rules
- **Precedence**: Local registry (`.blockbus/registry.json`) > Registry sources (`.blockbus/registry_sources.json`) > Built-in registry.
- **Policy**: Remote registry fetches and non-standard pip specs (URLs, VCS) are **disabled by default**.

## 6. UI / Dev API Contract Rules
- **Endpoint**: `/api/dev/packs` must return a JSON object with `ok: true` and a `packs` list.
- **Fields**: Each pack item must contain `dist`, `enabled`, `version`, `capabilities`, `provides`, and `entrypoints_by_group`.
- **Enabled Status**: The `enabled` field must accurately reflect the project's allowlist policy.
