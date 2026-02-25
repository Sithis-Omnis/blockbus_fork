from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Dict, Any

try:
    import tomllib
except Exception:  # py<3.11
    import tomli as tomllib

from .adapters import OpenAIAdapter, OpenAICompatibleAdapter, OllamaAdapter, LMStudioAdapter
from .memory import SQLiteMemory, MemoryBackend
from .tools import ToolRegistry
from .toolspec import GLOBAL_TOOLS
from .ops import OperatorRegistry, GLOBAL_OPS
from .catalog import SchemaRegistry
from .vectorstore import HashEmbeddingModel, SQLiteVectorStore, load_embedding_entrypoints, load_vectorstore_entrypoints

@dataclass
class LLMProfile:
    """A named LLM configuration.

    Profiles exist so a single project can use multiple models/endpoints
    (e.g. a cheap router + a strong writer + a local tool-caller).

    The runtime must remain usable when no profile system is configured.
    """

    provider: str = "openai"
    model: str = "gpt-4.1-mini"
    base_url: str = ""
    api_key_env: str = "OPENAI_API_KEY"
    temperature: float = 0.2
    max_output_tokens: int = 800
    # Optional: default system prompt for convenience llm.chat calls.
    system: str = ""
    # Optional: default json_mode for llm.* calls when params.json_mode is absent.
    json_mode_default: bool = False


# Backward compat alias (older code expects LLMConfig)
LLMConfig = LLMProfile

@dataclass
class MemoryConfig:
    backend: str = "sqlite"
    db_path: str = "blockbus.db"


@dataclass
class ToolProfile:
    """Project-level tool profile.

    A profile provides a stable name that maps to:
    - a tool name (ToolHub)
    - a state/config dict merged into args (defaults < node args)

    Profiles are stored in blockbus.toml under [tools.profiles.<name>].
    """

    tool: str
    state: Dict[str, Any] = field(default_factory=dict)

class Project:
    def __init__(
        self,
        root: Path,
        llm_cfg: LLMConfig,
        mem_cfg: MemoryConfig,
        *,
        llm_profiles: Optional[Dict[str, LLMProfile]] = None,
        llm_default_profile: str = "default",
        plugin_allow: Optional[list[str]] = None,
    ):
        self.root = root
        self.llm_cfg = llm_cfg  # legacy single-config view
        self.mem_cfg = mem_cfg
        self.llm_profiles: Dict[str, LLMProfile] = llm_profiles or {"default": llm_cfg}
        self.llm_default_profile = llm_default_profile if llm_default_profile else "default"
        if self.llm_default_profile not in self.llm_profiles:
            self.llm_default_profile = next(iter(self.llm_profiles.keys()), "default")
        self._llm_cache: Dict[str, Any] = {}
        self.plugin_allow: list[str] = [str(x) for x in (plugin_allow or []) if str(x).strip()]
        # Tool profiles loaded from blockbus.toml (project-level config/state).
        self.tool_profiles: Dict[str, ToolProfile] = {}
        # Tools hub: local tools + optional providers via entry points.
        self.tools = ToolRegistry()
        try:
            self.tools.load_entrypoints(allow=self.plugin_allow or None)
        except Exception:
            pass
        # Copy globally-registered tools (via @tool decorator).
        try:
            for _name, meta in GLOBAL_TOOLS.list().items():
                try:
                    self.tools.register(meta.name, meta.fn, spec=meta.spec)
                except Exception:
                    continue
        except Exception:
            pass
        # Structured payload schema registry (core schemas registered by default).
        # Plugins may register additional schemas at runtime.
        self.schemas = SchemaRegistry()
        try:
            self.schemas.load_entrypoints(allow=self.plugin_allow or None)
        except Exception:
            pass
        self.memory = self._make_memory()

        # Repair policy (gate-level casts). Fail-closed by default.
        self.repair_allow_llm = False
        self.repair_llm_allowed_schemas: list[str] = []
        self.repair_llm_profile: str | None = None
        self.repair_max_input_chars: int = 8000

        # Optional local-first vector search (semantic memory). Disabled by default.
        self.embedder = None
        self.vector_store = None
        # Default LLM adapter (legacy surface). This MUST be lazy: do not instantiate
        # adapters (e.g. OpenAI) during project load/init.
        self.llm = None
        # Circuit operator registry (plugins).
        self.ops = OperatorRegistry()
        # Copy globally-registered ops (via @op decorator).
        for _name, meta in GLOBAL_OPS.list().items():
            self.ops.register_meta(meta)
        # Register built-in ops specs (discoverability for UI/doctor).
        try:
            from .ops.builtins import register_builtin_ops
            register_builtin_ops(self.ops)
        except Exception:
            pass
        # Load entrypoint-based plugins (optional).
        self.ops.load_entrypoints(allow=self.plugin_allow or None)

        # Optional UI metadata registry (lazy; best-effort).
        self._ui = None

    @property
    def ui(self):
        """Return the optional UI registry (or None).

        The runtime MUST NOT depend on UI metadata. So this registry is loaded
        lazily and failures are swallowed.
        """
        if self._ui is None:
            try:
                from .ui import UIRegistry

                reg = UIRegistry()
                reg.ensure_loaded(allow=self.plugin_allow or None)
                self._ui = reg
            except Exception:
                self._ui = None
        return self._ui

    @staticmethod
    def init(root: str | Path, *, provider: str="openai", model: str="gpt-4.1-mini", base_url: str="") -> "Project":
        root = Path(root).resolve()
        root.mkdir(parents=True, exist_ok=True)
        (root / "circuits").mkdir(exist_ok=True)
        (root / "prompts").mkdir(exist_ok=True)
        (root / "runs").mkdir(exist_ok=True)
        (root / ".blockbus").mkdir(exist_ok=True)
        # config
        cfg = f"""[llm]
# Default profile name used by llm.* ops when they do not specify a profile.
default_profile = "main"

# Legacy single-profile keys (still supported). Prefer llm.profiles.<name>.
provider = "{provider}"
model = "{model}"
api_key_env = "OPENAI_API_KEY"
base_url = "{base_url}"
temperature = 0.2
max_output_tokens = 800
# Optional: legacy default system prompt for convenience llm.chat calls.
# system = "You are a helpful assistant."
# json_mode_default = false

[llm.profiles.main]
provider = "{provider}"
model = "{model}"
api_key_env = "OPENAI_API_KEY"
base_url = "{base_url}"
temperature = 0.2
max_output_tokens = 800
# Optional: default system prompt injected by llm.chat when no system/developer/machine is provided.
# system = "You are a helpful assistant."
# Optional: default json_mode for llm.* nodes (when params.json_mode absent).
# json_mode_default = false

[memory]
backend = "sqlite"
db_path = "blockbus.db"

[repair]
# Gate/edge repair is off by default. Enable only if you understand the implications.
allow_llm = false
# Optional: restrict which schemas LLM repair may target. Empty = deny all.
llm_allowed_schemas = []
# Optional: which llm profile to use for repair (defaults to llm.default_profile).
# llm_profile = "main"
max_input_chars = 8000

[vector]
# Optional local-first semantic memory (NO external API).
enabled = false
backend = "sqlite"         # sqlite | <plugin name>
db_path = "blockbus_vectors.db"
embedder = "hash"          # hash | <plugin name>
dim = 256

[ops]
# Optional: Python modules to import before running circuits (operator plugins)
modules = []

[tools]
# Optional: Python modules to import before running circuits (tool plugins)
modules = []
"""
        (root / "blockbus.toml").write_text(cfg, encoding="utf-8")
        # prompt
        (root / "prompts" / "chat.prompt").write_text(
            """Mémoire utile (extraits) :
{{memory.context}}

Utilisateur :
{{input.text}}

Assistant :
""", encoding="utf-8"
        )
        # circuit
        (root / "circuits" / "chat.yaml").write_text(
            """version: 1
steps:
  - input.normalize: {}

  - memory.search:
      in:
        scope: "private:chat"
        query: "$input.text"
        k: 8
      out:
        text: memory.context

  - llm.prompt:
      template_file: prompts/chat.prompt
      out:
        text: output.text

  - memory.add:
      in:
        scope: "private:chat"
        text: "$output.text"

  - output.text: {}
""", encoding="utf-8"
        )

        # echo circuit (LLM-free starter)
        (root / "circuits" / "echo.yaml").write_text(
            """version: 1
steps:
  - input.normalize: {}

  - prompt.compose:
      parts:
        - {env: "input.text"}
      joiner: ""
      out:
        text: output.text

  - output.text: {}
""",
            encoding="utf-8",
        )
        # main
        (root / "main.py").write_text(
            """from blockbus import Project, load_circuit, run_circuit

p = Project.load(".")
# Default starter circuit depends on your provider (LLM-free if provider=none)
default_circuit = "circuits/echo.yaml" if p.llm_cfg.provider in ("none","disabled") else "circuits/chat.yaml"
spec = load_circuit(default_circuit)

print(run_circuit(p, spec, input_text="Bonjour !"))
""",
            encoding="utf-8",
        )
        # gitignore
        gi = (root / ".gitignore")
        if not gi.exists():
            gi.write_text(".venv/\n__pycache__/\n.blockbus/\nblockbus.db\nruns/\n", encoding="utf-8")
        return Project.load(root)

    @staticmethod
    def load(root: str | Path) -> "Project":
        root = Path(root).resolve()
        cfg_path = root / "blockbus.toml"
        if not cfg_path.exists():
            # backward compat
            legacy = root / "cogstack.toml"
            if legacy.exists():
                cfg_path = legacy
            else:
                raise FileNotFoundError("blockbus.toml not found. Run: blockbus init .")
        data = tomllib.loads(cfg_path.read_text(encoding="utf-8"))
        llm_d = data.get("llm", {})
        mem_d = data.get("memory", {})
        vec_d = data.get("vector", {})
        repair_d = data.get("repair", {})
        ops_d = data.get("ops", {})
        tools_d = data.get("tools", {})
        plugins_d = data.get("plugins", {})

        plugin_allow: list[str] = []
        try:
            if isinstance(plugins_d, dict):
                allow = plugins_d.get("allow")
                if isinstance(allow, list):
                    plugin_allow = [str(x) for x in allow if str(x).strip()]
        except Exception:
            plugin_allow = []

        # Optional: capabilities policy can filter allowlist in strict mode.
        try:
            from .packs.policy import filter_allow_by_policy
            plugin_allow, _notes = filter_allow_by_policy(root, plugin_allow, plugins_cfg=plugins_d)
        except Exception:
            pass

        def _load_system_text(d: dict) -> str:
            """Resolve system/system_file into a concrete system prompt string.

            Notes
            -----
            - Backward-compatible: if neither is provided, returns "".
            - `system_file` is resolved relative to the project root.
            """
            try:
                s = d.get("system")
                if s is not None and str(s).strip():
                    return str(s)
            except Exception:
                pass
            try:
                sf = d.get("system_file")
                if sf is not None and str(sf).strip():
                    pth = (root / str(sf)).resolve()
                    return pth.read_text(encoding="utf-8")
            except Exception:
                pass
            return ""

        # Defaults (legacy single-profile surface)
        default_like = LLMProfile(
            provider=str(llm_d.get("provider", "openai")),
            model=str(llm_d.get("model", "gpt-4.1-mini")),
            base_url=str(llm_d.get("base_url", "")),
            api_key_env=str(llm_d.get("api_key_env", "OPENAI_API_KEY")),
            temperature=float(llm_d.get("temperature", 0.2)),
            max_output_tokens=int(llm_d.get("max_output_tokens", 800)),
            system=_load_system_text(llm_d) if isinstance(llm_d, dict) else "",
            json_mode_default=bool(llm_d.get("json_mode_default", False)) if isinstance(llm_d, dict) else False,
        )

        # Profiles table (preferred)
        profiles: Dict[str, LLMProfile] = {}
        profs = llm_d.get("profiles") if isinstance(llm_d, dict) else None
        if isinstance(profs, dict):
            for name, pd in profs.items():
                if not isinstance(pd, dict):
                    continue
                cfg = LLMProfile(
                    provider=str(pd.get("provider", default_like.provider)),
                    model=str(pd.get("model", default_like.model)),
                    base_url=str(pd.get("base_url", default_like.base_url)),
                    api_key_env=str(pd.get("api_key_env", default_like.api_key_env)),
                    temperature=float(pd.get("temperature", default_like.temperature)),
                    max_output_tokens=int(pd.get("max_output_tokens", default_like.max_output_tokens)),
                    system=_load_system_text(pd) if isinstance(pd, dict) else default_like.system,
                    json_mode_default=bool(pd.get("json_mode_default", default_like.json_mode_default)) if isinstance(pd, dict) else default_like.json_mode_default,
                )
                profiles[str(name)] = cfg

        if not profiles:
            profiles = {"default": default_like}

        default_profile = str(llm_d.get("default_profile", llm_d.get("default", "default")))
        if default_profile not in profiles:
            default_profile = next(iter(profiles.keys()), "default")

        llm_cfg = profiles.get(default_profile, default_like)
        mem_cfg = MemoryConfig(
            backend=str(mem_d.get("backend","sqlite")),
            db_path=str(mem_d.get("db_path","blockbus.db")),
        )
        p = Project(root, llm_cfg, mem_cfg, llm_profiles=profiles, llm_default_profile=default_profile, plugin_allow=plugin_allow)

        # Repair policy (project-level).
        try:
            if isinstance(repair_d, dict):
                p.repair_allow_llm = bool(repair_d.get("allow_llm", False))
                p.repair_llm_profile = str(repair_d.get("llm_profile")) if repair_d.get("llm_profile") else None
                p.repair_max_input_chars = int(repair_d.get("max_input_chars", 8000))
                als = repair_d.get("llm_allowed_schemas") or repair_d.get("allowed_schemas") or []
                if isinstance(als, str):
                    als = [als]
                if isinstance(als, (list, tuple, set)):
                    p.repair_llm_allowed_schemas = [str(x) for x in als if str(x).strip()]
        except Exception:
            pass


        # Tool profiles (optional)
        try:
            profs = tools_d.get("profiles") if isinstance(tools_d, dict) else None
            if isinstance(profs, dict):
                for pname, pd in profs.items():
                    if not isinstance(pd, dict):
                        continue
                    tool_name = str(pd.get("tool", "") or "")
                    if not tool_name:
                        continue
                    st = pd.get("state", {})
                    st2 = dict(st) if isinstance(st, dict) else {}
                    p.tool_profiles[str(pname)] = ToolProfile(tool=tool_name, state=st2)
        except Exception:
            p.tool_profiles = {}

        # Vector config (optional)
        try:
            if isinstance(vec_d, dict) and bool(vec_d.get("enabled", False)):
                # Embedder: plugins first, then hash fallback.
                emb_name = str(vec_d.get("embedder", vec_d.get("embedding", "hash")))
                dim = int(vec_d.get("dim", 256))
                models = load_embedding_entrypoints()
                p.embedder = models.get(emb_name) if models else None
                if p.embedder is None:
                    p.embedder = HashEmbeddingModel(dim=dim)

                # Store: plugins can provide a factory, otherwise SQLiteVectorStore.
                store_backend = str(vec_d.get("backend", "sqlite"))
                store_path = str(vec_d.get("db_path", vec_d.get("path", "blockbus_vectors.db")))
                stores = load_vectorstore_entrypoints()
                factory = stores.get(store_backend)
                if callable(factory):
                    p.vector_store = factory(root / store_path)
                else:
                    p.vector_store = SQLiteVectorStore(root / store_path)
        except Exception:
            # Soft-fail: semantic memory is optional.
            p.embedder = None
            p.vector_store = None
        # Import configured operator modules (if any).
        mods = ops_d.get("modules", []) if isinstance(ops_d, dict) else []
        if isinstance(mods, list):
            try:
                p.ops.import_modules([str(x) for x in mods if str(x).strip()])
                from .ops.registry import GLOBAL_OPS
                for _name, meta in GLOBAL_OPS.list().items():
                    if p.ops.get(meta.name) is None:
                        p.ops.register_meta(meta)
            except Exception:
                pass

        # Import configured tool modules (if any).
        tmods = tools_d.get("modules", []) if isinstance(tools_d, dict) else []
        if isinstance(tmods, list):
            for mod in [str(x) for x in tmods if str(x).strip()]:
                try:
                    __import__(mod)
                except Exception:
                    continue
            # Re-copy GLOBAL_TOOLS in case modules registered new ones.
            try:
                from .toolspec import GLOBAL_TOOLS as _GT
                for _name, meta in _GT.list().items():
                    try:
                        if p.tools.list().get(meta.name) is None:
                            p.tools.register(meta.name, meta.fn, spec=meta.spec)
                    except Exception:
                        continue
            except Exception:
                pass
        return p

    def get_llm(self, profile: Optional[str] = None):
        """Return an adapter for a given profile name (or the default profile).

        Notes
        -----
        - This method is intentionally **lazy**: it must not be called during
          project init/load unless the caller is about to run an `llm.*` op.
        - Profile names may be given as:
            - "main" / "router" (short)
            - "llm.main" / "llm.router" (namespaced, UI-friendly)
        - The returned adapter is cached per profile. A profile with provider=none
          caches `None`.
        """
        name = profile or self.llm_default_profile
        name = str(name)
        if name.startswith('llm.'):
            name = name[len('llm.'):]

        # Backward compat: if user assigned `project.llm`, use it for the default profile.
        if (profile is None or name == self.llm_default_profile) and getattr(self, 'llm', None) is not None:
            return getattr(self, 'llm')

        if name in self._llm_cache:
            return self._llm_cache[name]

        cfg = self.llm_profiles.get(name)
        if cfg is None:
            raise KeyError(f'Unknown LLM profile: {name}')

        adapter = self._make_llm_from_cfg(cfg)
        # Expose on legacy surface for default profile only.
        if profile is None or name == self.llm_default_profile:
            self.llm = adapter
        self._llm_cache[name] = adapter
        return adapter

    def _make_llm_from_cfg(self, cfg: LLMProfile):
        prov = cfg.provider.lower()
        if prov == 'openai':
            return OpenAIAdapter(model=cfg.model)

        if prov == 'ollama':
            base = cfg.base_url or 'http://localhost:11434'
            if base.rstrip('/').endswith('/v1'):
                try:
                    import os
                    api_key = os.getenv(cfg.api_key_env, 'unused')
                    return OpenAICompatibleAdapter(base_url=base, api_key=api_key, model=cfg.model)
                except Exception:
                    base = base[:-len('/v1')]
            return OllamaAdapter(model=cfg.model, base_url=base)

        if prov == 'lmstudio':
            base = cfg.base_url or 'http://localhost:1234/v1'
            import os
            api_key = os.getenv(cfg.api_key_env, 'unused')
            return LMStudioAdapter(model=cfg.model, base_url=base, api_key=api_key)

        if prov in ('openai_compat','openai-compatible','compatible'):
            base = cfg.base_url
            if not base:
                raise ValueError('base_url required for openai_compat')
            import os
            api_key = os.getenv(cfg.api_key_env, 'unused')
            return OpenAICompatibleAdapter(base_url=base, api_key=api_key, model=cfg.model)

        if prov in ('none','disabled'):
            return None
        raise ValueError(f'Unknown provider: {prov}')

    def _make_memory(self) -> MemoryBackend:
        if self.mem_cfg.backend == 'sqlite':
            return SQLiteMemory(self.root / self.mem_cfg.db_path)
        raise ValueError(f'Unknown memory backend: {self.mem_cfg.backend}')
