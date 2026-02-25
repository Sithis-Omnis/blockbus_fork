# Black book: definitions with no static usage (auto-generated)

This list is *conservative* and based on static scanning. Items here are **not deleted**.
They are flagged for human review (could be future hooks, legacy leftovers, or truly dead code).

Total entries: **46**

| module | file:line | symbol | kind | signature | notes |
|---|---|---|---|---|---|
| `blockbus.amc.agent` | `src/blockbus/amc/agent.py:31` | `AMC.check` | method | `(self, incoming)` | no .name usage found |
| `blockbus.amc.families` | `src/blockbus/amc/families.py:17` | `HomeostaticReflex._constraint` | method | `(state, incoming)` | no .name usage found |
| `blockbus.blocks` | `src/blockbus/blocks.py:25` | `memory_search` | function | `(scope, k)` | no name usage found |
| `blockbus.blocks` | `src/blockbus/blocks.py:34` | `memory_add` | function | `(scope, text_path)` | no name usage found |
| `blockbus.blocks` | `src/blockbus/blocks.py:41` | `llm_prompt` | function | `(template, *, max_tokens, temperature)` | no name usage found |
| `blockbus.catalog` | `src/blockbus/catalog.py:129` | `SchemaRegistry.parse_structured` | method | `(self, obj)` | no .name usage found |
| `blockbus.config` | `src/blockbus/config.py:118` | `ProjectConfig.q` | method | `(s)` | no .name usage found |
| `blockbus.config` | `src/blockbus/config.py:166` | `detect_openai_key` | function | `()` | no name usage found |
| `blockbus.connectors.base` | `src/blockbus/connectors/base.py:24` | `Connector` | class | `` | no name usage found |
| `blockbus.core.state` | `src/blockbus/core/state.py:110` | `RunContext.stream` | method | `(self, event_type, **fields)` | no .name usage found |
| `blockbus.core.state` | `src/blockbus/core/state.py:125` | `unwrap_project` | function | `(ctx)` | no name usage found |
| `blockbus.ir.graph` | `src/blockbus/ir/graph.py:51` | `IRNode.opcode` | method | `(self)` | no .name usage found |
| `blockbus.ir.graph` | `src/blockbus/ir/graph.py:55` | `IRNode.opcode` | method | `(self, v)` | no .name usage found |
| `blockbus.ir.graph` | `src/blockbus/ir/graph.py:91` | `IREdge.condition` | method | `(self)` | no .name usage found |
| `blockbus.ir.graph` | `src/blockbus/ir/graph.py:95` | `IREdge.condition` | method | `(self, v)` | no .name usage found |
| `blockbus.ir.graph` | `src/blockbus/ir/graph.py:115` | `CognitiveGraph.next_edges` | method | `(self, current_id)` | no .name usage found |
| `blockbus.ir.link_suggest` | `src/blockbus/ir/link_suggest.py:43` | `_has_view_overlap` | function | `(a, b)` | no name usage found |
| `blockbus.ir.link_suggest` | `src/blockbus/ir/link_suggest.py:140` | `_find_chain` | function | `(start, goal, trans, max_hops)` | no name usage found |
| `blockbus.memory` | `src/blockbus/memory.py:28` | `MemoryBackend.search_top_k` | method | `(self, scope, query, top_k)` | no .name usage found |
| `blockbus.message` | `src/blockbus/message.py:62` | `Epistemic.normalized_confidence` | method | `(self)` | no .name usage found |
| `blockbus.message` | `src/blockbus/message.py:138` | `Message.short` | method | `(self)` | no .name usage found |
| `blockbus.message` | `src/blockbus/message.py:200` | `Message.core_json` | method | `(self)` | no .name usage found |
| `blockbus.message` | `src/blockbus/message.py:206` | `Message.ext_json` | method | `(self)` | no .name usage found |
| `blockbus.message` | `src/blockbus/message.py:246` | `Message.upgrade_structured` | method | `(self, schemas)` | no .name usage found |
| `blockbus.ops.registry` | `src/blockbus/ops/registry.py:79` | `OpMeta.dump_spec` | method | `(self)` | no .name usage found |
| `blockbus.ports` | `src/blockbus/ports.py:28` | `Port` | class | `` | no name usage found |
| `blockbus.project` | `src/blockbus/project.py:334` | `Project._load_system_text` | method | `(d)` | no .name usage found |
| `blockbus.runtime.compiler` | `src/blockbus/runtime/compiler.py:11` | `ActCompiler` | class | `` | no name usage found |
| `blockbus.runtime.runner` | `src/blockbus/runtime/runner.py:56` | `_act_message` | function | `(scene, act)` | no name usage found |
| `blockbus.runtime.runner` | `src/blockbus/runtime/runner.py:65` | `_decision_message` | function | `(scene, act, reasons, flags)` | no name usage found |
| `blockbus.schemas.core` | `src/blockbus/schemas/core.py:263` | `make_structured` | function | `(schema_uri, data)` | no name usage found |
| `blockbus.secrets` | `src/blockbus/secrets.py:38` | `_try_keyring_get` | function | `(key)` | no name usage found |
| `blockbus.stack` | `src/blockbus/stack.py:17` | `Stack.then` | method | `(self, block)` | no .name usage found |
| `blockbus.stack` | `src/blockbus/stack.py:28` | `Stack.run_text` | method | `(self, input_text, *, ctx)` | no .name usage found |
| `blockbus.tools` | `src/blockbus/tools.py:47` | `ToolProvider.list_tool_specs` | method | `(self)` | no .name usage found |
| `blockbus.tools` | `src/blockbus/tools.py:50` | `ToolProvider.get_tool_spec` | method | `(self, tool_name)` | no .name usage found |
| `blockbus.ui.dev_api` | `src/blockbus/ui/dev_api.py:106` | `Handler.log_message` | method | `(self, format, *args)` | no .name usage found |
| `blockbus.ui.dev_api` | `src/blockbus/ui/dev_api.py:109` | `Handler.do_OPTIONS` | method | `(self)` | no .name usage found |
| `blockbus.ui.dev_api` | `src/blockbus/ui/dev_api.py:112` | `Handler.do_GET` | method | `(self)` | no .name usage found |
| `blockbus.ui.dev_api` | `src/blockbus/ui/dev_api.py:205` | `Handler.do_POST` | method | `(self)` | no .name usage found |
| `blockbus.ui.dev_api` | `src/blockbus/ui/dev_api.py:314` | `Handler.sink` | method | `(ev)` | no .name usage found |
| `blockbus.ui.serve` | `src/blockbus/ui/serve.py:122` | `Handler.log_message` | method | `(self, format, *args)` | no .name usage found |
| `blockbus.ui.serve` | `src/blockbus/ui/serve.py:125` | `Handler.do_OPTIONS` | method | `(self)` | no .name usage found |
| `blockbus.ui.serve` | `src/blockbus/ui/serve.py:132` | `Handler.do_GET` | method | `(self)` | no .name usage found |
| `blockbus.ui.serve` | `src/blockbus/ui/serve.py:231` | `Handler.do_POST` | method | `(self)` | no .name usage found |
| `blockbus.ui.serve` | `src/blockbus/ui/serve.py:321` | `Handler.sink` | method | `(ev)` | no .name usage found |

## Details

Each entry below includes a small source excerpt to help review intent without deleting code.

### `AMC.check`
- **Module:** `blockbus.amc.agent`
- **Location:** `src/blockbus/amc/agent.py:31`

```text
    def check(self, incoming: Message) -> List[str]:
        violations: List[str] = []
        for c in self.constraints:
            violations.extend(c(self.state, incoming))
        return violations

    def update(self, incoming: Message) -> None:
```

### `HomeostaticReflex._constraint`
- **Module:** `blockbus.amc.families`
- **Location:** `src/blockbus/amc/families.py:17`

```text
        def _constraint(state: Dict[str, Any], incoming: Message):
            viol = []
            for k, (lo, hi) in self.bounds.items():
                v = float(state.get(k, 0.0))
                if v < lo or v > hi:
                    viol.append(f"{k} out of bounds [{lo}, {hi}] = {v}")
            return viol
```

### `memory_search`
- **Module:** `blockbus.blocks`
- **Location:** `src/blockbus/blocks.py:25`

```text
def memory_search(scope: str="private:chat", k: int=6) -> BlockFn:
    def _b(env: Dict[str, Any], ctx):
        q = env.get("input",{}).get("text","")
        items = ctx.memory.search(scope, q, k)
        env.setdefault("memory", {})
        env["memory"]["items"] = items
        env["memory"]["context"] = "\n".join([it.get("text") or "" for it in items if it.get("text")])
```

### `memory_add`
- **Module:** `blockbus.blocks`
- **Location:** `src/blockbus/blocks.py:34`

```text
def memory_add(scope: str="private:chat", text_path: str="output.text") -> BlockFn:
    def _b(env: Dict[str, Any], ctx):
        t = dotted_get(env, text_path, None)
        if t:
            ctx.memory.add(scope, text=str(t))
    return _b

```

### `llm_prompt`
- **Module:** `blockbus.blocks`
- **Location:** `src/blockbus/blocks.py:41`

```text
def llm_prompt(template: str, *, max_tokens: int=512, temperature: float=0.2) -> BlockFn:
    def _b(env: Dict[str, Any], ctx):
        prompt = render_template(template, env)
        res = ctx.llm.complete(prompt, max_tokens=max_tokens, temperature=temperature)
        env.setdefault("llm", {})
        env["llm"]["prompt"] = prompt
        env["llm"]["text"] = res.get("text","")
```

### `SchemaRegistry.parse_structured`
- **Module:** `blockbus.catalog`
- **Location:** `src/blockbus/catalog.py:129`
- **Doc first-line:** Parse a dict into a *core* structured payload.

```text
    def parse_structured(self, obj: Dict[str, Any]) -> StructuredPayload:
        """Parse a dict into a *core* structured payload.

        This is strict by design: unknown schemas raise.
        """
        v = self.validate(obj)
        # `validate()` returns StructuredBase; narrow it for callers.
```

### `ProjectConfig.q`
- **Module:** `blockbus.config`
- **Location:** `src/blockbus/config.py:118`

```text
        def q(s: str) -> str:
            return '"' + s.replace('"', '\"') + '"'

        lines = []
        lines.append("[llm]")
        lines.append(f"provider = {q(self.llm.provider)}")
        lines.append(f"model = {q(self.llm.model)}")
```

### `detect_openai_key`
- **Module:** `blockbus.config`
- **Location:** `src/blockbus/config.py:166`

```text
def detect_openai_key() -> bool:
    # Convenience check used by CLI "doctor".
    return bool(os.environ.get("OPENAI_API_KEY"))
```

### `Connector`
- **Module:** `blockbus.connectors.base`
- **Location:** `src/blockbus/connectors/base.py:24`
- **Doc first-line:** A connector is a typed morphism between message spaces with optional state side-effects.

```text
class Connector(Protocol):
    """A connector is a typed morphism between message spaces with optional state side-effects."""

    name: str
    in_port: PortSpec

    def handle(self, scene: "Scene", m: Message) -> ConnectorResult:  # noqa: F821
```

### `RunContext.stream`
- **Module:** `blockbus.core.state`
- **Location:** `src/blockbus/core/state.py:110`
- **Doc first-line:** Convenience hook for streaming/progress events.

```text
    def stream(self, event_type: str, **fields: Any) -> None:
        """Convenience hook for streaming/progress events.

        This is intentionally tiny: it standardizes `type`, `ts`, and `run_id`.
        """
        ev: Dict[str, Any] = {
            "type": str(event_type),
```

### `unwrap_project`
- **Module:** `blockbus.core.state`
- **Location:** `src/blockbus/core/state.py:125`
- **Doc first-line:** Accept either Project or RunContext, return Project.

```text
def unwrap_project(ctx: Any) -> Any:
    """Accept either Project or RunContext, return Project."""
    if isinstance(ctx, RunContext):
        return ctx.project
    return ctx
```

### `IRNode.opcode`
- **Module:** `blockbus.ir.graph`
- **Location:** `src/blockbus/ir/graph.py:51`
- **Decorators:** property

```text
    def opcode(self) -> str:  # legacy
        return self.op

    @opcode.setter
    def opcode(self, v: str) -> None:  # legacy
        self.op = str(v)

```

### `IRNode.opcode`
- **Module:** `blockbus.ir.graph`
- **Location:** `src/blockbus/ir/graph.py:55`
- **Decorators:** opcode.setter

```text
    def opcode(self, v: str) -> None:  # legacy
        self.op = str(v)


@dataclass(init=False)
class IREdge:
    src: str
```

### `IREdge.condition`
- **Module:** `blockbus.ir.graph`
- **Location:** `src/blockbus/ir/graph.py:91`
- **Decorators:** property

```text
    def condition(self) -> Optional[str]:
        return self.when

    @condition.setter
    def condition(self, v: Optional[str]) -> None:
        self.when = v

```

### `IREdge.condition`
- **Module:** `blockbus.ir.graph`
- **Location:** `src/blockbus/ir/graph.py:95`
- **Decorators:** condition.setter

```text
    def condition(self, v: Optional[str]) -> None:
        self.when = v


@dataclass
class CognitiveGraph:
    """A directed graph of IRNode and IREdge."""
```

### `CognitiveGraph.next_edges`
- **Module:** `blockbus.ir.graph`
- **Location:** `src/blockbus/ir/graph.py:115`

```text
    def next_edges(self, current_id: str) -> List[IREdge]:
        return [e for e in self.edges if e.src == current_id]
```

### `_has_view_overlap`
- **Module:** `blockbus.ir.link_suggest`
- **Location:** `src/blockbus/ir/link_suggest.py:43`

```text
def _has_view_overlap(a: Sequence[str], b: Sequence[str]) -> bool:
    return any(_is_view_schema(x) for x in _schema_overlap(a, b))


def _tool_name_from_params(project, params: Dict[str, Any]) -> str:
    prof = params.get("profile") or params.get("tool_profile")
    if isinstance(prof, str) and prof in getattr(project, "tool_profiles", {}):
```

### `_find_chain`
- **Module:** `blockbus.ir.link_suggest`
- **Location:** `src/blockbus/ir/link_suggest.py:140`

```text
def _find_chain(start: List[str], goal: List[str], trans: List[Tuple[str, List[str], List[str]]], max_hops: int) -> Optional[List[str]]:
    if max_hops <= 0:
        return None
    start_set = set(start)
    goal_set = set(goal)
    if not start_set or not goal_set:
        return None
```

### `MemoryBackend.search_top_k`
- **Module:** `blockbus.memory`
- **Location:** `src/blockbus/memory.py:28`
- **Doc first-line:** Alias for :meth:`search` using 'top_k' naming.

```text
    def search_top_k(self, scope: str, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Alias for :meth:`search` using 'top_k' naming."""
        return self.search(scope, query, k=top_k)

class SQLiteMemory(MemoryBackend):
    """SQLite memory with migrations and optional FTS5."""
    def __init__(self, db_path: str | Path):
```

### `Epistemic.normalized_confidence`
- **Module:** `blockbus.message`
- **Location:** `src/blockbus/message.py:62`

```text
    def normalized_confidence(self) -> Optional[float]:
        if self.confidence is None:
            return None
        return clamp01(float(self.confidence))


class Privacy(BaseModel):
```

### `Message.short`
- **Module:** `blockbus.message`
- **Location:** `src/blockbus/message.py:138`

```text
    def short(self) -> str:
        base = f"{self.meta.message_id[:8]} {self.payload.kind}"
        if self.payload.kind == "text" and self.payload.text:
            return base + f" {self.payload.text[:60]!r}"
        if self.payload.kind == "structured" and self.payload.structured:
            return base + f" {self.payload.structured.schema_uri}"
        return base
```

### `Message.core_json`
- **Module:** `blockbus.message`
- **Location:** `src/blockbus/message.py:200`
- **Doc first-line:** JSON for the stable transport core (aliases enabled: `schema`, etc.).

```text
    def core_json(self) -> str:
        """JSON for the stable transport core (aliases enabled: `schema`, etc.)."""
        import json

        return json.dumps(self.core_dict(), ensure_ascii=False)

    def ext_json(self) -> str:
```

### `Message.ext_json`
- **Module:** `blockbus.message`
- **Location:** `src/blockbus/message.py:206`
- **Doc first-line:** JSON for the extension layer.

```text
    def ext_json(self) -> str:
        """JSON for the extension layer."""
        import json

        return json.dumps(self.ext_dict(), ensure_ascii=False)

    def to_wire(self) -> Dict[str, Any]:
```

### `Message.upgrade_structured`
- **Module:** `blockbus.message`
- **Location:** `src/blockbus/message.py:246`
- **Doc first-line:** Best-effort upgrade of a graftable structured payload.

```text
    def upgrade_structured(self, schemas: "SchemaRegistry") -> "Message":
        """Best-effort upgrade of a graftable structured payload.

        If this message carries a `StructuredUnknown` and a SchemaRegistry now
        knows that schema, we re-validate and replace the payload with the
        concrete model.

```

### `OpMeta.dump_spec`
- **Module:** `blockbus.ops.registry`
- **Location:** `src/blockbus/ops/registry.py:79`

```text
    def dump_spec(self) -> Optional[Dict[str, Any]]:
        return self.spec.model_dump() if self.spec else None


class OperatorRegistry:
    def __init__(self):
        self._ops: Dict[str, OpMeta] = {}
```

### `Port`
- **Module:** `blockbus.ports`
- **Location:** `src/blockbus/ports.py:28`

```text
class Port:
    spec: PortSpec
    description: str = ""

    def accepts(self, m: Message) -> bool:
        return self.spec.accepts(m)
```

### `Project._load_system_text`
- **Module:** `blockbus.project`
- **Location:** `src/blockbus/project.py:334`
- **Doc first-line:** Resolve system/system_file into a concrete system prompt string.

```text
        def _load_system_text(d: dict) -> str:
            """Resolve system/system_file into a concrete system prompt string.

            Notes
            -----
            - Backward-compatible: if neither is provided, returns "".
            - `system_file` is resolved relative to the project root.
```

### `ActCompiler`
- **Module:** `blockbus.runtime.compiler`
- **Location:** `src/blockbus/runtime/compiler.py:11`
- **Doc first-line:** Produces candidate cognitive acts (ACT) from an incoming message.

```text
class ActCompiler(Protocol):
    """Produces candidate cognitive acts (ACT) from an incoming message."""

    def compile(self, scene: "Scene", incoming: Message) -> List[ActV1]:  # noqa: F821
        ...


```

### `_act_message`
- **Module:** `blockbus.runtime.runner`
- **Location:** `src/blockbus/runtime/runner.py:56`

```text
def _act_message(scene: Scene, act: ActV1) -> Message:
    return Message(
        meta=Meta(sender=Sender(kind="agent", id="compiler"), trace_id=scene.trace_id, scene_id=scene.scene_id),
        epistemic=Epistemic(mode="plan", status="plan"),
        payload=Payload.structured_payload(act),
        refs=Refs(acts=[act.act_id]),
    )
```

### `_decision_message`
- **Module:** `blockbus.runtime.runner`
- **Location:** `src/blockbus/runtime/runner.py:65`

```text
def _decision_message(scene: Scene, act: ActV1, reasons: List[str], flags: List[str]) -> Message:
    d = DecisionV1(decision="reject_act", rationale_refs=[act.act_id], risk_flags=flags)
    return Message(
        meta=Meta(sender=Sender(kind="system", id="verifier"), trace_id=scene.trace_id, scene_id=scene.scene_id),
        epistemic=Epistemic(mode="evaluation"),
        payload=Payload.structured_payload(d),
        refs=Refs(acts=[act.act_id]),
```

### `make_structured`
- **Module:** `blockbus.schemas.core`
- **Location:** `src/blockbus/schemas/core.py:263`
- **Doc first-line:** Instantiate a *core* structured payload.

```text
def make_structured(schema_uri: str, data: dict):
    """Instantiate a *core* structured payload.

    This is strict by design and will raise on unknown schema URIs.
    Use `make_structured_any(...)` if you want graftable behavior.
    """

```

### `_try_keyring_get`
- **Module:** `blockbus.secrets`
- **Location:** `src/blockbus/secrets.py:38`

```text
def _try_keyring_get(key: str) -> Optional[str]:
    try:
        import keyring  # type: ignore
        return keyring.get_password("blockbus", key)
    except Exception:
        return None

```

### `Stack.then`
- **Module:** `blockbus.stack`
- **Location:** `src/blockbus/stack.py:17`

```text
    def then(self, block: BlockFn) -> "Stack":
        self.blocks.append(block)
        return self

    def run(self, ctx, *, input_text: str, env: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        env = dict(env or {})
        env["input_text"] = input_text
```

### `Stack.run_text`
- **Module:** `blockbus.stack`
- **Location:** `src/blockbus/stack.py:28`

```text
    def run_text(self, input_text: str, *, ctx=None) -> str:
        if ctx is None:
            # minimal ad-hoc context
            class _Ctx: pass
            c = _Ctx()
            c.llm = self.llm
            c.memory = self.memory
```

### `ToolProvider.list_tool_specs`
- **Module:** `blockbus.tools`
- **Location:** `src/blockbus/tools.py:47`

```text
    def list_tool_specs(self) -> Dict[str, Dict[str, Any]]:  # pragma: no cover
        ...

    def get_tool_spec(self, tool_name: str) -> Dict[str, Any]:  # pragma: no cover
        ...


```

### `ToolProvider.get_tool_spec`
- **Module:** `blockbus.tools`
- **Location:** `src/blockbus/tools.py:50`

```text
    def get_tool_spec(self, tool_name: str) -> Dict[str, Any]:  # pragma: no cover
        ...


def _accepts_kwargs(fn: Callable[..., Any]) -> bool:
    import inspect

```

### `Handler.log_message`
- **Module:** `blockbus.ui.dev_api`
- **Location:** `src/blockbus/ui/dev_api.py:106`

```text
        def log_message(self, format: str, *args) -> None:  # noqa: A003
            return

        def do_OPTIONS(self):  # noqa: N802
            _json_response(self, 200, {"ok": True}, cors_origin=cfg.cors_origin)

        def do_GET(self):  # noqa: N802
```

### `Handler.do_OPTIONS`
- **Module:** `blockbus.ui.dev_api`
- **Location:** `src/blockbus/ui/dev_api.py:109`

```text
        def do_OPTIONS(self):  # noqa: N802
            _json_response(self, 200, {"ok": True}, cors_origin=cfg.cors_origin)

        def do_GET(self):  # noqa: N802
            if self.path.rstrip("/") == "/api/dev/ping":
                return _json_response(self, 200, {"ok": True, "ts": datetime.now(timezone.utc).isoformat()}, cors_origin=cfg.cors_origin)
            if self.path.rstrip("/") == "/api/dev/catalog":
```

### `Handler.do_GET`
- **Module:** `blockbus.ui.dev_api`
- **Location:** `src/blockbus/ui/dev_api.py:112`

```text
        def do_GET(self):  # noqa: N802
            if self.path.rstrip("/") == "/api/dev/ping":
                return _json_response(self, 200, {"ok": True, "ts": datetime.now(timezone.utc).isoformat()}, cors_origin=cfg.cors_origin)
            if self.path.rstrip("/") == "/api/dev/catalog":
                try:
                    root = cfg.project_path
                    load_secrets(root)
```

### `Handler.do_POST`
- **Module:** `blockbus.ui.dev_api`
- **Location:** `src/blockbus/ui/dev_api.py:205`

```text
        def do_POST(self):  # noqa: N802
            p = self.path.rstrip("/")
            if p == "/api/dev/blocks":
                if not cfg.allow_write_artifacts:
                    return _json_response(self, 403, {"ok": False, "error": "write disabled (start server with --allow-write-artifacts)"}, cors_origin=cfg.cors_origin)
                if cfg.require_header:
                    if (self.headers.get("X-BlockBus-Dev-Write") or "").strip() != "1":
```

### `Handler.sink`
- **Module:** `blockbus.ui.dev_api`
- **Location:** `src/blockbus/ui/dev_api.py:314`

```text
            def sink(ev: dict):
                try:
                    events.append(ev)
                except Exception:
                    return

            # Run
```

### `Handler.log_message`
- **Module:** `blockbus.ui.serve`
- **Location:** `src/blockbus/ui/serve.py:122`

```text
        def log_message(self, format: str, *args) -> None:  # noqa: A003
            return

        def do_OPTIONS(self):  # noqa: N802
            # for /api/dev/*
            if self.path.startswith("/api/"):
                return _json_response(self, 200, {"ok": True}, cors_origin=cfg.cors_origin)
```

### `Handler.do_OPTIONS`
- **Module:** `blockbus.ui.serve`
- **Location:** `src/blockbus/ui/serve.py:125`

```text
        def do_OPTIONS(self):  # noqa: N802
            # for /api/dev/*
            if self.path.startswith("/api/"):
                return _json_response(self, 200, {"ok": True}, cors_origin=cfg.cors_origin)
            self.send_response(204)
            self.end_headers()

```

### `Handler.do_GET`
- **Module:** `blockbus.ui.serve`
- **Location:** `src/blockbus/ui/serve.py:132`

```text
        def do_GET(self):  # noqa: N802
            p = self.path.split("?", 1)[0]
            if p.rstrip("/") == "/api/dev/ping":
                return _json_response(self, 200, {"ok": True, "ts": datetime.now(timezone.utc).isoformat()}, cors_origin=cfg.cors_origin)

            if p.rstrip("/") == "/api/dev/catalog":
                try:
```

### `Handler.do_POST`
- **Module:** `blockbus.ui.serve`
- **Location:** `src/blockbus/ui/serve.py:231`

```text
        def do_POST(self):  # noqa: N802
            p = self.path.split("?", 1)[0]
            if p.rstrip("/") == "/api/dev/blocks":
                if not dev_cfg.allow_write_artifacts:
                    return _json_response(self, 403, {"ok": False, "error": "write disabled (start server with --allow-write-artifacts)"}, cors_origin=cfg.cors_origin)
                if dev_cfg.require_header:
                    if (self.headers.get("X-BlockBus-Dev-Write") or "").strip() != "1":
```

### `Handler.sink`
- **Module:** `blockbus.ui.serve`
- **Location:** `src/blockbus/ui/serve.py:321`

```text
            def sink(ev: dict):
                try:
                    events.append(ev)
                except Exception:
                    return

            try:
```

