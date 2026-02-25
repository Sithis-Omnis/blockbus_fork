from __future__ import annotations
from pathlib import Path
import json
import typer
from rich.console import Console
from rich.panel import Panel
from .project import Project
from .secrets import set_secret, load_secrets
from .circuit.loader import load_circuit
from .circuit.runner import run_circuit, run_circuit_async
from .circuit.compile import compile_circuit
from .runtime.artifacts import NdjsonEventSink, write_graph_json, write_state_json, default_run_id, make_run_dir
from .ir import graph_to_dict, graph_from_dict
from .runtime.run import run_graph
from .macroblocks import load_blocks_from_project_root, merge_blocks, expand_blocks_in_graph_dict
from .utils import dotted_get
app = typer.Typer(add_completion=False, help="BlockBus CLI (trace-first circuit runner)")
secrets_app = typer.Typer(add_completion=False, help="Manage secrets (API keys, tokens)")
ops_app = typer.Typer(add_completion=False, help="Circuit operator plugins")
ui_app = typer.Typer(add_completion=False, help="Optional UI metadata for blocks")
graph_app = typer.Typer(add_completion=False, help="Run/audit IR graphs (no-code UI wire format)")
craft_app = typer.Typer(add_completion=False, help="Scaffold plugin packs or local stubs (craft)")
config_app = typer.Typer(add_completion=False, help="Edit project configuration (blockbus.toml)")
llm_app = typer.Typer(add_completion=False, help="Manage LLM profiles in blockbus.toml")

template_app = typer.Typer(add_completion=False, help="Manage project templates")
app.add_typer(template_app, name="template")

@template_app.command("list")
def template_list():
    """List available project templates."""
    from .scaffold import TEMPLATES
    from rich.table import Table
    table = Table(title="BlockBus Project Templates")
    table.add_column("Name", style="cyan")
    table.add_column("Summary", style="green")
    for t in TEMPLATES.values():
        table.add_row(t.name, t.summary)
    console.print(table)
catalog_app = typer.Typer(add_completion=False, help="Export UI-ready catalogs (ops/specs/ui/schemas)")
packs_app = typer.Typer(add_completion=False, help="Install/enable optional plugin packs")
packs_registry_app = typer.Typer(add_completion=False, help="Manage alias registry for packs")
packs_registry_sources_app = typer.Typer(add_completion=False, help="Manage registry sources (files/URLs)")
packs_lock_app = typer.Typer(add_completion=False, help="Manage plugins.lock.json (normalize/freeze)")
app.add_typer(secrets_app, name="secrets")
app.add_typer(ops_app, name="ops")
app.add_typer(ui_app, name="ui")
app.add_typer(graph_app, name="graph")
app.add_typer(craft_app, name="craft")
app.add_typer(config_app, name="config")
app.add_typer(llm_app, name="llm")
app.add_typer(catalog_app, name="catalog")
app.add_typer(packs_app, name="packs")
packs_app.add_typer(packs_registry_app, name="registry")
packs_registry_app.add_typer(packs_registry_sources_app, name="sources")
packs_app.add_typer(packs_lock_app, name="lock")
console = Console()


def _issues_to_json(issues: list[dict]) -> dict:
    has_error = any(str(i.get("severity")) == "error" for i in issues)
    return {"ok": not has_error, "issues": issues}
def _find_project_root(path: Path) -> Path:
    p = path.resolve()
    if p.is_file():
        p = p.parent
    cur = p
    for _ in range(10):
        if (cur / "blockbus.toml").exists() or (cur / "cogstack.toml").exists():
            return cur
        if cur.parent == cur:
            break
        cur = cur.parent
    return p
def _load_toml_dict(root: Path) -> dict:
    cfg = root / "blockbus.toml"
    if not cfg.exists():
        raise FileNotFoundError("blockbus.toml not found")
    try:
        import tomllib
    except Exception:
        import tomli as tomllib  # type: ignore
    return tomllib.loads(cfg.read_text(encoding="utf-8"))
def _parse_value(s: str):
    txt = str(s)
    low = txt.strip().lower()
    if low in ("true", "false"):
        return low == "true"
    # json object/array
    if txt.strip().startswith("{") or txt.strip().startswith("["):
        try:
            return json.loads(txt)
        except Exception:
            return txt
    # int / float
    try:
        if "." in txt:
            return float(txt)
        return int(txt)
    except Exception:
        return txt
def _dotted_set_dict(d: dict, path: str, value):
    parts = [p for p in str(path).split(".") if p]
    if not parts:
        return
    cur = d
    for p in parts[:-1]:
        if p not in cur or not isinstance(cur[p], dict):
            cur[p] = {}
        cur = cur[p]
    cur[parts[-1]] = value
def _dotted_get_dict(d: dict, path: str):
    parts = [p for p in str(path).split(".") if p]
    cur = d
    for p in parts:
        if not isinstance(cur, dict) or p not in cur:
            return None
        cur = cur[p]
    return cur
def _toml_quote(s: str) -> str:
    return '"' + str(s).replace('"', '\\"') + '"'
def _toml_value(v) -> str:
    if v is None:
        return ""  # caller decides
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, str):
        return _toml_quote(v)
    if isinstance(v, list):
        items = ", ".join(_toml_value(x) for x in v)
        return f"[{items}]"
    if isinstance(v, dict):
        # should not happen here
        return _toml_quote(json.dumps(v, ensure_ascii=False))
    return _toml_quote(str(v))
def _dump_toml(data: dict) -> str:
    """A tiny TOML writer for BlockBus configs.
    It preserves values but not comments/ordering.
    This is acceptable for MVP config editing.
    """
    preferred = ["llm", "memory", "vector", "ops", "runtime"]
    keys = preferred + [k for k in data.keys() if k not in preferred]
    lines: list[str] = []
    def write_table(prefix: str, table: dict):
        # Scalars first
        for k in sorted(table.keys()):
            v = table[k]
            if isinstance(v, dict):
                continue
            lines.append(f"{k} = {_toml_value(v)}")
        # Nested tables
        for k in sorted(table.keys()):
            v = table[k]
            if not isinstance(v, dict):
                continue
            name = f"{prefix}.{k}" if prefix else k
            lines.append("")
            lines.append(f"[{name}]")
            write_table(name, v)
    for k in keys:
        if k not in data:
            continue
        v = data[k]
        if not isinstance(v, dict):
            # top-level scalar (rare)
            lines.append(f"{k} = {_toml_value(v)}")
            continue
        lines.append(f"[{k}]")
        write_table(k, v)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
@app.command()
def init(
    path: str = typer.Argument(".", help="Project directory"),
    name: str = typer.Option("", "--name", help="Optional project name (creates a subdirectory)", show_default=False),
    template: str = typer.Option("", "--template", help="Project template (ex: chat_agent)"),
    provider: str = typer.Option("openai", "--provider", "-p", help="openai|ollama|lmstudio|openai_compat|none"),
    model: str = typer.Option("gpt-4.1-mini", "--model", "-m", help="Model name"),
    base_url: str = typer.Option("", "--base-url", help="Required for openai_compat; optional for others"),
    venv: bool = typer.Option(False, "--venv", help="Create a .venv using python -m venv"),
    git: bool = typer.Option(False, "--git", help="Initialize a git repository"),
    ui: bool = typer.Option(False, "--ui", help="Create optional UI scaffolding files (does not affect runtime)"),
):
    """Create a new BlockBus project (config + starter circuit + prompt)."""
    root = Path(path)
    if name.strip():
        root = root / name.strip()
    Project.init(root, provider=provider, model=model, base_url=base_url)
    if template:
        from .scaffold import apply_template
        tpl_files = apply_template(template, root)
        console.print(f"[green]Applied template '{template}':[/green] {', '.join(tpl_files)}")
    if venv:
        try:
            import subprocess
            subprocess.check_call(["python", "-m", "venv", str(root / ".venv")])
        except Exception:
            pass
    if git:
        try:
            import subprocess
            subprocess.check_call(["git", "init"], cwd=str(root))
        except Exception:
            pass
    if ui:
        try:
            (root / "ui").mkdir(exist_ok=True)
            (root / "ui" / "README.md").write_text(
                """# UI workspace (optional)\n\nThis folder is safe to delete.\n\nA UI can read:\n- runs/<run_id>/graph.json\n- runs/<run_id>/events.ndjson\n- runs/<run_id>/state.json\n- (optional) runs/<run_id>/ui.json\n""",
                encoding="utf-8",
            )
        except Exception:
            pass
    console.print(
        Panel.fit(
            f"Initialized BlockBus project in: {root.resolve()}\n"
            f"- blockbus.toml\n- circuits/chat.yaml\n- circuits/echo.yaml\n- prompts/chat.prompt\n- runs/",
            title="blockbus init",
        )
    )
@app.command()
def quickstart():
    """Happy path in ~5 minutes (local LLM + UI + run)."""
    msg = """# BlockBus quickstart (local)

## 1) Create a project

Ollama (recommended):
  blockbus init . --provider ollama --model llama3.1:8b

LM Studio (OpenAI-compatible local server):
  blockbus init . --provider lmstudio --model <your_model_name>

## 2) Test your LLM

  blockbus llm test --path .

## 3) Start the no-code UI + dev API (no npm)

  blockbus up

## 4) Run a prompt from the UI

In the UI:
- Workflow tab: click **Minimal LLM** (creates a graph)
- Edit the prompt in **input.user_text**
- Run tab: tick **DEV**, then **Run now**

## 5) Save artifacts (optional)

Export graph.json from the UI and run:
  blockbus graph run --path . --graph graph.json --export

Artifacts go to runs/<run_id>/

Docs:
- docs/guide/01_quickstart_local_llm.md
"""
    console.print(Panel.fit(msg, title="blockbus quickstart"))
@config_app.command("get")
def config_get(
    key: str = typer.Argument(..., help="Dotted path (e.g. llm.profiles.main.model)"),
    path: str = typer.Option(".", "--path", help="Project path"),
    as_json: bool = typer.Option(False, "--json", help="Output JSON"),
):
    """Get a configuration value from blockbus.toml."""
    root = _find_project_root(Path(path))
    data = _load_toml_dict(root)
    val = _dotted_get_dict(data, key)
    if as_json:
        console.print_json(data={"key": key, "value": val})
    else:
        console.print(val)
@config_app.command("set")
def config_set(
    key: str = typer.Argument(..., help="Dotted path (e.g. llm.profiles.main.model)"),
    value: str = typer.Argument(..., help="Value (string, number, bool, or JSON)"),
    path: str = typer.Option(".", "--path", help="Project path"),
):
    """Set a configuration value in blockbus.toml.
    Note: this rewrites blockbus.toml in a normalized format (comments may be lost).
    """
    root = _find_project_root(Path(path))
    data = _load_toml_dict(root)
    _dotted_set_dict(data, key, _parse_value(value))
    txt = _dump_toml(data)
    (root / "blockbus.toml").write_text(txt, encoding="utf-8")
    console.print(f"Updated {key} in {root / 'blockbus.toml'}")
@config_app.command("llm-profiles")
def config_llm_profiles(
    path: str = typer.Option(".", "--path", help="Project path"),
    as_json: bool = typer.Option(False, "--json", help="Output JSON"),
):
    """List configured LLM profiles (names)."""
    root = _find_project_root(Path(path))
    data = _load_toml_dict(root)
    llm = data.get("llm", {}) if isinstance(data, dict) else {}
    profs = {}
    if isinstance(llm, dict):
        profs = llm.get("profiles", {}) if isinstance(llm.get("profiles", {}), dict) else {}
    names = sorted([str(k) for k in profs.keys()])
    default_name = str(llm.get("default_profile", llm.get("default", "default"))) if isinstance(llm, dict) else "default"
    if as_json:
        console.print_json(data={"default_profile": default_name, "profiles": names})
    else:
        console.print(f"default_profile: {default_name}")
        for n in names:
            console.print(f"- {n}")
@config_app.command("llm-set-default")
def config_llm_set_default(
    name: str = typer.Argument(..., help="Profile name"),
    path: str = typer.Option(".", "--path", help="Project path"),
):
    """Set llm.default_profile."""
    root = _find_project_root(Path(path))
    data = _load_toml_dict(root)
    _dotted_set_dict(data, "llm.default_profile", str(name))
    (root / "blockbus.toml").write_text(_dump_toml(data), encoding="utf-8")
    console.print(f"Set llm.default_profile = {name}")
def _normalize_profile_name(name: str) -> str:
    """Accept 'router' or 'llm.router' and normalize to 'router'."""
    n = (name or "").strip()
    if n.startswith("llm."):
        n = n[4:]
    return n
@llm_app.command("list")
def llm_list(
    path: str = typer.Option(".", "--path", help="Project path"),
    as_json: bool = typer.Option(False, "--json", help="Output JSON"),
):
    """List configured LLM profiles."""
    root = _find_project_root(Path(path))
    data = _load_toml_dict(root)
    llm = data.get("llm", {}) if isinstance(data, dict) else {}
    profiles = {}
    if isinstance(llm, dict):
        profiles = llm.get("profiles", {}) if isinstance(llm.get("profiles", {}), dict) else {}
    default_name = str(llm.get("default_profile", llm.get("default", "main"))) if isinstance(llm, dict) else "main"
    names = sorted(str(k) for k in profiles.keys())
    payload = {
        "default_profile": f"llm.{_normalize_profile_name(default_name)}" if default_name else "llm.main",
        "profiles": [f"llm.{_normalize_profile_name(n)}" for n in names],
    }
    if as_json:
        console.print_json(data=payload)
        return
    console.print(f"default_profile: {payload['default_profile']}")
    for n in payload["profiles"]:
        console.print(f"- {n}")
@llm_app.command("show")
def llm_show(
    name: str = typer.Argument("main", help="Profile name (router or llm.router)"),
    path: str = typer.Option(".", "--path", help="Project path"),
):
    """Show a single LLM profile."""
    root = _find_project_root(Path(path))
    data = _load_toml_dict(root)
    n = _normalize_profile_name(name) or "main"
    prof = _dotted_get_dict(data, f"llm.profiles.{n}")
    if prof is None:
        console.print(f"No such profile: llm.{n}")
        raise typer.Exit(code=2)
    console.print_json(data={"name": f"llm.{n}", "profile": prof})
@llm_app.command("create")
def llm_create(
    name: str = typer.Option(..., "-n", "--name", help="Profile name (router or llm.router)"),
    provider: str = typer.Option(..., "-p", "--provider", help="openai|ollama|lmstudio|openai_compat|none"),
    model: str = typer.Option(..., "-m", "--model", help="Model name"),
    base_url: str = typer.Option("", "--base-url", help="Optional endpoint (required for openai_compat)"),
    api_key_env: str = typer.Option("OPENAI_API_KEY", "--api-key-env", help="Env var holding API key"),
    temperature: float = typer.Option(0.2, "--temperature", help="Sampling temperature"),
    max_output_tokens: int = typer.Option(800, "--max-output-tokens", help="Max output tokens"),
    set_default: bool = typer.Option(False, "--set-default", help="Also set as default_profile"),
    path: str = typer.Option(".", "--path", help="Project path"),
):
    """Create or update an LLM profile in blockbus.toml."""
    root = _find_project_root(Path(path))
    data = _load_toml_dict(root)
    n = _normalize_profile_name(name)
    if not n:
        raise typer.BadParameter("Profile name is required")
    prof = {
        "provider": str(provider),
        "model": str(model),
        "base_url": str(base_url),
        "api_key_env": str(api_key_env),
        "temperature": float(temperature),
        "max_output_tokens": int(max_output_tokens),
    }
    # Ensure containers exist
    if "llm" not in data or not isinstance(data.get("llm"), dict):
        data["llm"] = {}
    if "profiles" not in data["llm"] or not isinstance(data["llm"].get("profiles"), dict):
        data["llm"]["profiles"] = {}
    data["llm"]["profiles"][n] = prof
    if set_default:
        data["llm"]["default_profile"] = n
    (root / "blockbus.toml").write_text(_dump_toml(data), encoding="utf-8")
    console.print(f"Saved profile llm.{n}")
@llm_app.command("delete")
def llm_delete(
    name: str = typer.Argument(..., help="Profile name (router or llm.router)"),
    path: str = typer.Option(".", "--path", help="Project path"),
):
    """Delete an LLM profile."""
    root = _find_project_root(Path(path))
    data = _load_toml_dict(root)
    n = _normalize_profile_name(name)
    profs = _dotted_get_dict(data, "llm.profiles")
    if not isinstance(profs, dict) or n not in profs:
        console.print(f"No such profile: llm.{n}")
        raise typer.Exit(code=2)
    del profs[n]
    # If default was deleted, keep it as-is (user should set explicitly)
    (root / "blockbus.toml").write_text(_dump_toml(data), encoding="utf-8")
    console.print(f"Deleted profile llm.{n}")
@llm_app.command("set-default")
def llm_set_default(
    name: str = typer.Argument(..., help="Profile name (router or llm.router)"),
    path: str = typer.Option(".", "--path", help="Project path"),
):
    """Set llm.default_profile."""
    root = _find_project_root(Path(path))
    data = _load_toml_dict(root)
    n = _normalize_profile_name(name)
    prof = _dotted_get_dict(data, f"llm.profiles.{n}")
    if prof is None:
        console.print(f"No such profile: llm.{n}")
        raise typer.Exit(code=2)
    _dotted_set_dict(data, "llm.default_profile", n)
    (root / "blockbus.toml").write_text(_dump_toml(data), encoding="utf-8")
    console.print(f"Set default_profile = llm.{n}")
@secrets_app.command("set")
def secrets_set(
    name: str = typer.Argument(..., help="Secret name (e.g. OPENAI_API_KEY)"),
    value: str = typer.Option("", "--value", "-v", help="Secret value (if empty, prompted)"),
    path: str = typer.Option(".", "--path", help="Project path"),
):
    """Store a secret in keyring if available, otherwise in .blockbus/secrets.env."""
    root = _find_project_root(Path(path))
    if not value:
        value = typer.prompt(f"Value for {name}", hide_input=True)
    backend = set_secret(root, name, value)
    console.print(f"Saved secret [{name}] using {backend}.")
@app.command()
def run(
    circuit: str = typer.Option("circuits/chat.yaml", "--circuit", "-c", help="Circuit YAML path (relative to project root)"),
    input: str = typer.Option("", "--input", "-i", help="Input text"),
    path: str = typer.Option(".", "--path", help="Project path"),
    events: str = typer.Option("", "--events", help="Write kernel events as NDJSON"),
    export: bool = typer.Option(False, "--export", help="Export run artifacts to runs/<run_id>/"),
    run_id: str = typer.Option("", "--run-id", help="Run id (default: timestamp)"),
    graph_out: str = typer.Option("", "--graph-out", help="Write compiled graph JSON"),
    state_out: str = typer.Option("", "--state-out", help="Write final state JSON"),
    include_ui: bool = typer.Option(False, "--include-ui", help="Export optional UI metadata (runs/<run_id>/ui.json)"),
    async_mode: bool = typer.Option(False, "--async", help="Allow async ops (kernel.run_async)"),
    edge_strategy: str = typer.Option("first", "--edge-strategy", help="Kernel scheduling: first|all"),
    emit_legacy_edge_fire: bool = typer.Option(False, "--emit-legacy-edge-fire/--no-emit-legacy-edge-fire", help="Also emit legacy kernel.edge.fire events (default: off)")
):
    """Run a circuit once."""
    root = _find_project_root(Path(path))
    load_secrets(root)
    p = Project.load(root)
    spec = load_circuit(root / circuit)
    if not input:
        input = typer.prompt("Input")
    # Optional export directory
    run_dir = None
    if export:
        rid = run_id.strip() or default_run_id()
        run_dir = make_run_dir(root, rid)
        if not events:
            events = str(run_dir / "events.ndjson")
        if not graph_out:
            graph_out = str(run_dir / "graph.json")
        if not state_out:
            state_out = str(run_dir / "state.json")
        if include_ui:
            # resolved later
            pass
    # Prepare event sink
    sink_cm = None
    sink_fn = None
    if events:
        sink_cm = NdjsonEventSink(Path(events))
        sink_fn = sink_cm.__enter__()
    try:
        if async_mode:
            import asyncio
            out, st = asyncio.run(
                run_circuit_async(
                    p,
                    spec,
                    input_text=input,
                    state={},
                    copy_state=False,
                    event_sink=sink_fn,
                    return_state=True,
                    edge_strategy=edge_strategy,
                    emit_legacy_edge_fire=emit_legacy_edge_fire,
                )
            )
        else:
            out, st = run_circuit(
                p,
                spec,
                input_text=input,
                state={},
                copy_state=False,
                event_sink=sink_fn,
                return_state=True,
                edge_strategy=edge_strategy,
                emit_legacy_edge_fire=emit_legacy_edge_fire,
            )
    finally:
        if sink_cm is not None:
            sink_cm.__exit__(None, None, None)
    # Export artifacts
    if graph_out:
        try:
            g = compile_circuit(spec)
            write_graph_json(g, Path(graph_out))
        except Exception:
            pass
    if state_out:
        try:
            write_state_json(st, Path(state_out))
        except Exception:
            pass
    console.print(out)
    # Optional UI export
    if export and include_ui and run_dir is not None:
        try:
            from .runtime.artifacts import write_ui_json
            ui_path = run_dir / "ui.json"
            write_ui_json(getattr(p, "ui", None), ui_path)
        except Exception:
            pass
@graph_app.command("run")
def graph_run(
    graph: str = typer.Option("", "--graph", "-g", help="Graph JSON path (IR wire format)"),
    input: str = typer.Option("", "--input", "-i", help="Input text"),
    path: str = typer.Option(".", "--path", help="Project path"),
    events: str = typer.Option("", "--events", help="Write kernel events as NDJSON"),
    export: bool = typer.Option(False, "--export", help="Export run artifacts to runs/<run_id>/"),
    run_id: str = typer.Option("", "--run-id", help="Run id (default: timestamp)"),
    graph_out: str = typer.Option("", "--graph-out", help="Write graph JSON (echo)"),
    state_out: str = typer.Option("", "--state-out", help="Write final state JSON"),
    include_ui: bool = typer.Option(False, "--include-ui", help="Export optional UI metadata (runs/<run_id>/ui.json)"),
    async_mode: bool = typer.Option(False, "--async", help="Allow async ops (kernel.run_async)"),
    edge_strategy: str = typer.Option("first", "--edge-strategy", help="Kernel scheduling: first|all"),
    emit_legacy_edge_fire: bool = typer.Option(False, "--emit-legacy-edge-fire/--no-emit-legacy-edge-fire", help="Also emit legacy kernel.edge.fire events (default: off)")
):
    """Run an IR graph JSON (designed for no-code UIs)."""
    if not graph:
        raise typer.BadParameter("--graph is required")
    root = _find_project_root(Path(path))
    load_secrets(root)
    p = Project.load(root)
    gpath = (root / graph) if not Path(graph).is_absolute() else Path(graph)
    obj = json.loads(gpath.read_text(encoding="utf-8"))
    # Expand UI macro blocks (block.use) if present (graph.blocks or project blocks.json).
    try:
        blocks_payload = obj.get("blocks")
        blocks_file = load_blocks_from_project_root(root)
        blocks_all = merge_blocks(blocks_file, blocks_payload if isinstance(blocks_payload, dict) else {})
        if blocks_all:
            obj = expand_blocks_in_graph_dict(obj, blocks_all)
    except Exception:
        pass
    g = graph_from_dict(obj)
    if not input:
        input = typer.prompt("Input")
    run_dir = None
    if export:
        rid = run_id.strip() or default_run_id()
        run_dir = make_run_dir(root, rid)
        if not events:
            events = str(run_dir / "events.ndjson")
        if not graph_out:
            graph_out = str(run_dir / "graph.json")
        if not state_out:
            state_out = str(run_dir / "state.json")
    sink_cm = None
    sink_fn = None
    if events:
        sink_cm = NdjsonEventSink(Path(events))
        sink_fn = sink_cm.__enter__()
    try:
        if async_mode:
            import asyncio
            from .runtime.run import run_graph_async
            st = asyncio.run(run_graph_async(p, g, input_text=input, state={}, event_sink=sink_fn, edge_strategy=edge_strategy, emit_legacy_edge_fire=emit_legacy_edge_fire))
        else:
            st = run_graph(p, g, input_text=input, state={}, event_sink=sink_fn, edge_strategy=edge_strategy, emit_legacy_edge_fire=emit_legacy_edge_fire)
    finally:
        if sink_cm is not None:
            sink_cm.__exit__(None, None, None)
    if graph_out:
        try:
            write_graph_json(g, Path(graph_out))
        except Exception:
            pass
    if state_out:
        try:
            write_state_json(st, Path(state_out))
        except Exception:
            pass
    # Optional UI export
    if export and include_ui and run_dir is not None:
        try:
            from .runtime.artifacts import write_ui_json
            write_ui_json(getattr(p, "ui", None), run_dir / "ui.json")
        except Exception:
            pass
    console.print(dotted_get(st, "output.text", ""))


@graph_app.command("validate")
def graph_validate(
    graph: str = typer.Option("", "--graph", "-g", help="Graph JSON path (IR wire format)"),
    path: str = typer.Option(".", "--path", help="Project path"),
    strict: bool = typer.Option(False, "--strict", help="Treat unknown gate types as errors"),
    suggest: bool = typer.Option(True, "--suggest/--no-suggest", help="Include link suggestions (best-effort)"),
    out: str = typer.Option("", "--out", help="Write JSON report to a file"),
    as_json: bool = typer.Option(True, "--json/--text", help="Output machine-readable JSON"),
):
    """Validate an IR graph JSON (preflight; safe & conservative)."""
    if not graph:
        raise typer.BadParameter("--graph is required")
    root = _find_project_root(Path(path))
    load_secrets(root)
    p = Project.load(root)
    gpath = (root / graph) if not Path(graph).is_absolute() else Path(graph)
    obj = json.loads(gpath.read_text(encoding="utf-8"))

    # Expand UI macro blocks (block.use) if present (graph.blocks or project blocks.json).
    try:
        blocks_payload = obj.get("blocks")
        blocks_file = load_blocks_from_project_root(root)
        blocks_all = merge_blocks(blocks_file, blocks_payload if isinstance(blocks_payload, dict) else {})
        if blocks_all:
            obj = expand_blocks_in_graph_dict(obj, blocks_all)
    except Exception:
        pass

    g = graph_from_dict(obj)

    from .ir.validate import validate_graph

    issues = validate_graph(
        p,
        g,
        mode="strict" if strict else "warn",
        include_suggestions=bool(suggest),
    )

    payload = [
        {
            "code": i.code,
            "severity": i.severity,
            "message": i.message,
            "data": i.data,
            "suggest": i.suggest,
        }
        for i in issues
    ]
    rep = _issues_to_json(payload)

    if out:
        try:
            Path(out).write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except Exception:
            pass

    if as_json:
        console.print_json(data=rep)
    else:
        if rep["ok"]:
            console.print(Panel.fit("OK: aucune erreur", title="graph validate"))
        for it in payload:
            sev = str(it.get("severity"))
            console.print(f"[{sev}] {it.get('code')}: {it.get('message')}")

    if not rep["ok"]:
        raise typer.Exit(code=2)
@graph_app.command("doctor")
def graph_doctor(
    graph: str = typer.Option("", "--graph", "-g", help="Graph JSON path"),
    path: str = typer.Option(".", "--path", help="Project path"),
    out: str = typer.Option("", "--out", help="Write JSON report to a file"),
    as_json: bool = typer.Option(False, "--json", help="Output machine-readable JSON"),
    suggest: bool = typer.Option(True, "--suggest/--no-suggest", help="Include suggestions"),
    craft_local: bool = typer.Option(False, "--craft-local", help="Generate local op stubs for unknown ops"),
    craft_module: str = typer.Option("ops.local_ops", "--craft-module", help="Module path for generated stubs"),
    craft_plugin_out: str = typer.Option("", "--craft-plugin-out", help="Scaffold a plugin pack for unknown ops into this directory"),
    craft_plugin_name: str = typer.Option("bb_ext", "--craft-plugin-name", help="Plugin package name (normalized)"),
    autofix: bool = typer.Option(False, "--autofix", help="Write an autofixed graph (fill ports when unambiguous)"),
    autofix_out: str = typer.Option("", "--autofix-out", help="Output path for the autofixed graph JSON"),
    autofix_add_gates: bool = typer.Option(False, "--autofix-add-gates", help="Also add a port_contract gate when edge has no gate"),
    autofix_gate_mode: str = typer.Option("strict", "--autofix-gate-mode", help="port_contract mode when adding gates"),
    suggest_links: bool = typer.Option(False, "--suggest-links/--no-suggest-links", help="Suggest compatible links between existing nodes (ports/schemas)"),
    suggest_links_max_chain: int = typer.Option(2, "--suggest-links-max-chain", help="Max transducer chain length for link suggestions (0-2)"),
    suggest_links_limit: int = typer.Option(120, "--suggest-links-limit", help="Max number of link suggestions"),
    autofix_links: bool = typer.Option(False, "--autofix-links", help="Apply top link suggestions by inserting edges/transducers (safe; no param autowire)"),
    autofix_links_max_add: int = typer.Option(5, "--autofix-links-max", help="Max number of link suggestions to apply"),
    autofix_links_out: str = typer.Option("", "--autofix-links-out", help="Output path for link-autofixed graph JSON"),
):
    """Audit an IR graph JSON (unknown ops, missing specs, basic shape)."""
    if not graph:
        raise typer.BadParameter("--graph is required")
    root = _find_project_root(Path(path))
    load_secrets(root)
    p = Project.load(root)
    gpath = (root / graph) if not Path(graph).is_absolute() else Path(graph)
    obj = json.loads(gpath.read_text(encoding="utf-8"))
    g = graph_from_dict(obj)
    unknown_ops = []
    missing_specs = []
    for nid, n in g.nodes.items():
        op = str(getattr(n, "op", ""))
        if op in ("", None):
            continue
        if op in ("input.normalize", "memory.search", "memory.add", "memory.embed_add", "memory.embed_search", "memory.hybrid_search", "llm.prompt", "llm.chat", "guards.json_parse", "tools.call", "prompt.load", "prompt.save", "prompt.compose", "prompt.edit", "output.text"):
            continue
        if p.ops.get(op) is None:
            unknown_ops.append({"node": nid, "op": op})
        else:
            meta = p.ops.get_meta(op)
            if getattr(meta, "spec", None) is None:
                missing_specs.append({"node": nid, "op": op})
    report = {
        "graph": str(gpath),
        "entry": g.entry,
        "nodes": len(g.nodes),
        "edges": len(g.edges),
        "unknown_ops": unknown_ops,
        "missing_specs": missing_specs,
    }
    link_suggestions = None
    if suggest_links or autofix_links:
        try:
            from .ir.link_suggest import suggest_links as _suggest_links
            link_suggestions = _suggest_links(
                p,
                g,
                max_chain=max(0, min(2, int(suggest_links_max_chain))),
                direct_only=False,
                limit=max(1, int(suggest_links_limit)),
            )
            if suggest_links:
                report["link_suggestions"] = [
                    {
                        "src": s.src,
                        "dst": s.dst,
                        "src_port": s.src_port,
                        "dst_port": s.dst_port,
                        "chain": s.chain,
                        "score": s.score,
                        "overlap": s.overlap,
                        "reason": getattr(s, "reason", ""),
                    }
                    for s in link_suggestions
                ]
        except Exception as e:
            report["link_suggestions"] = {"error": str(e)}
    if autofix_links and link_suggestions is not None:
        try:
            from .ir.link_suggest import apply_link_suggestions
            info = apply_link_suggestions(
                p,
                g,
                link_suggestions,
                max_add=max(1, int(autofix_links_max_add)),
                add_gates=bool(autofix_add_gates),
                gate_mode=str(autofix_gate_mode),
            )
            out_path = Path(autofix_links_out) if autofix_links_out else gpath.with_suffix(".links_autofixed.json")
            out_path.write_text(json.dumps(graph_to_dict(g), indent=2, ensure_ascii=False), encoding="utf-8")
            report["autofix_links"] = {"out": str(out_path), **info}
        except Exception as e:
            report["autofix_links"] = {"error": str(e)}
    if autofix:
        try:
            from .ir.autofix import autofix_ports
            def _out_ports(op: str):
                meta = p.ops.get_meta(op)
                spec = getattr(meta, "spec", None)
                return getattr(spec, "out_ports", {}) if spec else {}
            def _in_ports(op: str):
                meta = p.ops.get_meta(op)
                spec = getattr(meta, "spec", None)
                return getattr(spec, "in_ports", {}) if spec else {}
            info = autofix_ports(
                g,
                get_out_ports=_out_ports,
                get_in_ports=_in_ports,
                add_port_contract_gate=autofix_add_gates,
                port_contract_mode=autofix_gate_mode,
            )
            out_path = Path(autofix_out) if autofix_out else (gpath.with_suffix(".autofixed.json"))
            out_path.write_text(json.dumps(graph_to_dict(g), indent=2, ensure_ascii=False), encoding="utf-8")
            report["autofix"] = {"out": str(out_path), **info}
        except Exception as e:
            report["autofix"] = {"error": str(e)}
    if suggest:
        suggestions = []
        if unknown_ops:
            suggestions.append({
                "type": "craft_plugin",
                "message": "Unknown ops found. You can scaffold a plugin pack and implement them.",
                "cmd": "blockbus craft plugin my_pack --ops " + " ".join(sorted({u['op'] for u in unknown_ops}))
            })
            suggestions.append({
                "type": "craft_plugin_out",
                "message": "Or let doctor scaffold a plugin pack into a directory.",
                "cmd": "blockbus graph doctor --graph <graph.json> --craft-plugin-out ./plugins --craft-plugin-name bb_ext"
            })
            suggestions.append({
                "type": "craft_local",
                "message": "For quick local development, generate stubs and add them to [ops].modules.",
                "cmd": "blockbus graph doctor --graph <graph.json> --craft-local"
            })
        if missing_specs:
            suggestions.append({
                "type": "add_opspec",
                "message": "Some ops have no OpSpec. UI and port_contract gates work better with OpSpec." ,
            })
        report["suggestions"] = suggestions
    if craft_local and unknown_ops:
        try:
            from .scaffold import craft_local_ops
            target = craft_local_ops(project_root=root, module=craft_module, ops=[u["op"] for u in unknown_ops])
            report["craft_local"] = {"module": craft_module, "file": str(target)}
            # Best-effort: add craft_module to blockbus.toml ops.modules
            cfg = root / "blockbus.toml"
            if cfg.exists():
                txt = cfg.read_text(encoding="utf-8")
                if "[ops]" in txt and craft_module not in txt:
                    # naive append into modules list
                    txt = txt.replace("modules = [", f"modules = [\n  \"{craft_module}\", ")
                    cfg.write_text(txt, encoding="utf-8")
        except Exception:
            pass
    if craft_plugin_out and unknown_ops:
        try:
            from .scaffold import craft_plugin
            res = craft_plugin(
                name=craft_plugin_name,
                out_dir=Path(craft_plugin_out).resolve(),
                ops=[u["op"] for u in unknown_ops],
                with_schemas=True,
                with_tools=True,
                with_ui=True,
            )
            report["craft_plugin"] = {
                "ok": res.ok,
                "root": str(res.root),
                "package": res.package,
                "created_files": res.created_files,
                "note": res.note,
            }
        except Exception:
            pass
    if out:
        Path(out).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    if as_json:
        console.print_json(data=report)
    else:
        console.print(f"Graph: {gpath}")
        console.print(f"Nodes: {len(g.nodes)} | Edges: {len(g.edges)} | Entry: {g.entry}")
        if unknown_ops:
            console.print(f"Unknown ops: {len(unknown_ops)}")
        if missing_specs:
            console.print(f"Missing specs: {len(missing_specs)}")
@llm_app.command("test")
def llm_test(
    path: str = typer.Option(".", "--path", help="Project path"),
    profile: str = typer.Option("", "--profile", "-n", help="Profile name (e.g. main or llm.main). Empty uses default."),
    prompt: str = typer.Option("ping", "--prompt", help="Test prompt"),
    max_tokens: int = typer.Option(32, "--max-tokens", help="Max output tokens"),
):
    """Ping-test an LLM profile (ollama / lmstudio / openai_compat).
    This command is intentionally focused on guided errors so a new user can
    get a local LLM working quickly.
    """
    root = _find_project_root(Path(path))
    try:
        load_secrets(root)
    except Exception:
        pass
    p = Project.load(root)
    prof_name = (profile or "").strip()
    if prof_name.startswith("llm."):
        prof_name = prof_name[len("llm."):]
    # Treat --profile as the default for this invocation (no file changes).
    if prof_name:
        p.llm_default_profile = prof_name
    prov = None
    try:
        cfg = p.llm_profiles.get(prof_name or p.llm_default_profile)
        prov = (cfg.provider or "").lower() if cfg else None
    except Exception:
        prov = None
    try:
        llm = p.get_llm(prof_name or None)
    except Exception as e:
        console.print(f"[red]LLM error[/red]: {e!r}")
        raise typer.Exit(code=2)
    if llm is None:
        console.print("[red]LLM is disabled[/red] (provider=none). Set a real provider in blockbus.toml.")
        raise typer.Exit(code=2)
    try:
        if hasattr(llm, "chat"):
            res = llm.chat([{"role": "user", "content": prompt}], max_tokens=max_tokens, temperature=0.0, json_mode=False)
        else:
            res = llm.complete(prompt, max_tokens=max_tokens, temperature=0.0, json_mode=False)
        out = (res or {}).get("text", "")
    except Exception as e:
        console.print(f"[red]LLM call failed[/red]: {e!r}")
        if prov == "ollama":
            console.print(
                """
[bold]Ollama hints[/bold]
- Start the server: [code]ollama serve[/code]
- Check models: [code]ollama list[/code]
- Pull a model: [code]ollama pull llama3.1:8b[/code]
"""
            )
        elif prov == "lmstudio":
            console.print(
                """
[bold]LM Studio hints[/bold]
- In LM Studio: start the local server (OpenAI compatible)
- Default base_url: [code]http://localhost:1234/v1[/code]
- Make sure the model is loaded
"""
            )
        elif prov in ("openai_compat", "openai-compatible", "compatible"):
            console.print(
                """
[bold]openai_compat hints[/bold]
- Verify base_url is correct (should end with [code]/v1[/code] for OpenAI-style APIs)
- Verify api_key_env is set (or set a dummy key for local servers)
"""
            )
        else:
            console.print(
                """
[bold]General hints[/bold]
- Verify provider/model/base_url in blockbus.toml
- For local servers: verify it is running and reachable
"""
            )
        raise typer.Exit(code=3)
    txt = f"profile: {prof_name or p.llm_default_profile}\nprovider: {prov or 'unknown'}\noutput: {str(out).strip()[:400]}"
    console.print(Panel.fit(txt, title="blockbus llm test"))
@app.command()
def chat(
    path: str = typer.Option(".", "--path", help="Project path"),
    circuit: str = typer.Option("circuits/chat.yaml", "--circuit", "-c", help="Circuit YAML path (relative to project root)"),
    profile: str = typer.Option("", "--profile", "-n", help="LLM profile for this session (e.g. main or llm.main)."),
):
    """Interactive chat (runs a circuit per turn)."""
    root = _find_project_root(Path(path))
    try:
        load_secrets(root)
    except Exception:
        pass
    p = Project.load(root)
    prof_name = (profile or "").strip()
    if prof_name.startswith("llm."):
        prof_name = prof_name[len("llm."):]
    if prof_name:
        p.llm_default_profile = prof_name
    spec = load_circuit(root / circuit)
    console.print(Panel.fit(f"Interactive chat via {circuit}. Ctrl+C to exit.", title="blockbus chat"))
    while True:
        try:
            msg = console.input("[bold cyan]you>[/] ")
        except (KeyboardInterrupt, EOFError):
            console.print("\nbye.")
            break
        try:
            out = run_circuit(p, spec, input_text=msg)
        except Exception as e:
            console.print(f"[red]run failed[/red]: {e!r}")
            continue
        console.print(f"[bold green]bb>[/] {out}")
@app.command()
def doctor(
    path: str = typer.Option(".", "--path", help="Project path"),
    graph: bool = typer.Option(False, "--graph", help="Compile a circuit and audit the IR graph"),
    circuit: str = typer.Option("circuits/chat.yaml", "--circuit", "-c", help="Circuit YAML path (relative to project root)"),
    out: str = typer.Option("", "--out", help="Write JSON report to a file"),
    as_json: bool = typer.Option(False, "--json", help="Output machine-readable JSON"),
    suggest: bool = typer.Option(True, "--suggest/--no-suggest", help="Include suggestions"),
    craft_local: bool = typer.Option(False, "--craft-local", help="Generate local op stubs for unknown ops"),
    craft_module: str = typer.Option("ops.local_ops", "--craft-module", help="Module path for generated stubs"),
    craft_plugin_out: str = typer.Option("", "--craft-plugin-out", help="Scaffold a plugin pack for unknown ops into this directory"),
    craft_plugin_name: str = typer.Option("bb_ext", "--craft-plugin-name", help="Plugin package name (normalized)"),
    autofix: bool = typer.Option(False, "--autofix", help="Write an autofixed graph (fill ports when unambiguous)"),
    autofix_out: str = typer.Option("", "--autofix-out", help="Output path for the autofixed graph JSON"),
    autofix_add_gates: bool = typer.Option(False, "--autofix-add-gates", help="Also add a port_contract gate when edge has no gate"),
    autofix_gate_mode: str = typer.Option("strict", "--autofix-gate-mode", help="port_contract mode when adding gates"),
):
    """Diagnostics.
    - Default: basic project checks.
    - With --graph: compile the circuit and report unknown ops + missing specs.
    """
    root = _find_project_root(Path(path))
    report: dict = {
        "project_root": str(root),
        "config": str((root / "blockbus.toml")) if (root / "blockbus.toml").exists() else None,
        "secrets_file": str(root / ".blockbus" / "secrets.env"),
        "providers": ["openai", "openai_compat", "ollama", "lmstudio", "none"],
    }
    if not graph:
        if out:
            Path(out).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        if as_json:
            console.print_json(data=report)
        else:
            console.print(f"Project root: {root}")
            cfg = root / "blockbus.toml"
            console.print(f"Config: {cfg if cfg.exists() else '(missing)'}")
            console.print(f"Secrets env-file: {root / '.blockbus' / 'secrets.env'}")
            console.print("Providers supported: openai, openai_compat, ollama, lmstudio, none")
            console.print("Tip: run `blockbus help quickstart` for a happy path.")
        return
    try:
        load_secrets(root)
    except Exception:
        pass
    p = Project.load(root)
    spec = load_circuit(root / circuit)
    g = compile_circuit(spec)
    builtins = {
        "input.normalize",
        "input.user_text",
        "debug.tap",
        "memory.search",
        "memory.add",
        "memory.embed_add",
        "memory.embed_search",
        "memory.hybrid_search",
        "llm.prompt",
        "llm.chat",
        "guards.json_parse",
        "tools.call",
        "prompt.load",
        "prompt.save",
        "prompt.compose",
        "prompt.edit",
        "transduce.to_text",
        "transduce.parse_json",
        "ingress.merge_text",
        "output.text",
    }
    unknown_ops = []
    missing_specs = []
    for nid, n in g.nodes.items():
        op_name = str(n.op)
        if op_name.startswith("kernel.") or op_name.startswith("flow."):
            continue
        if op_name in builtins:
            continue
        meta = p.ops.get_meta(op_name) if hasattr(p, "ops") else None
        if meta is None:
            unknown_ops.append({"node_id": nid, "op": op_name})
        else:
            if getattr(meta, "spec", None) is None:
                missing_specs.append({"node_id": nid, "op": op_name})
    report["graph"] = {
        "nodes": len(g.nodes),
        "edges": len(g.edges),
        "entry": g.entry,
        "unknown_ops": unknown_ops,
        "missing_specs": missing_specs,
        "graph": graph_to_dict(g),
    }
    if autofix:
        try:
            from .ir.autofix import autofix_ports
            def _out_ports(op: str):
                meta = p.ops.get_meta(op)
                spec2 = getattr(meta, "spec", None)
                return getattr(spec2, "out_ports", {}) if spec2 else {}
            def _in_ports(op: str):
                meta = p.ops.get_meta(op)
                spec2 = getattr(meta, "spec", None)
                return getattr(spec2, "in_ports", {}) if spec2 else {}
            info = autofix_ports(
                g,
                get_out_ports=_out_ports,
                get_in_ports=_in_ports,
                add_port_contract_gate=autofix_add_gates,
                port_contract_mode=autofix_gate_mode,
            )
            out_path = Path(autofix_out) if autofix_out else (root / "graphs" / "autofixed.graph.json")
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(graph_to_dict(g), indent=2, ensure_ascii=False), encoding="utf-8")
            report["graph"]["autofix"] = {"out": str(out_path), **info}
        except Exception as e:
            report["graph"]["autofix"] = {"error": str(e)}
    if suggest:
        sugg = []
        if unknown_ops:
            sugg.append({
                "type": "craft_plugin",
                "cmd": "blockbus craft plugin my_pack --ops " + " ".join(sorted({u['op'] for u in unknown_ops})),
            })
            sugg.append({
                "type": "craft_plugin_out",
                "cmd": "blockbus doctor --graph --craft-plugin-out ./plugins --craft-plugin-name bb_ext",
            })
            sugg.append({
                "type": "craft_local",
                "cmd": f"blockbus doctor --graph --craft-local --craft-module {craft_module}",
            })
        if missing_specs:
            sugg.append({"type": "add_opspec"})
        report["graph"]["suggestions"] = sugg
    if craft_local and unknown_ops:
        try:
            from .scaffold import craft_local_ops
            target = craft_local_ops(project_root=root, module=craft_module, ops=[u["op"] for u in unknown_ops])
            report["graph"]["craft_local"] = {"module": craft_module, "file": str(target)}
        except Exception:
            pass
    if craft_plugin_out and unknown_ops:
        try:
            from .scaffold import craft_plugin
            res = craft_plugin(
                name=craft_plugin_name,
                out_dir=Path(craft_plugin_out).resolve(),
                ops=[u["op"] for u in unknown_ops],
                with_schemas=True,
                with_tools=True,
                with_ui=True,
            )
            report["graph"]["craft_plugin"] = {
                "ok": res.ok,
                "root": str(res.root),
                "package": res.package,
                "created_files": res.created_files,
                "note": res.note,
            }
        except Exception:
            pass
    if out:
        Path(out).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    if as_json:
        console.print_json(data=report)
        return
    console.print(f"Graph audit: {circuit}")
    console.print(f"Nodes: {len(g.nodes)} | Edges: {len(g.edges)} | Entry: {g.entry}")
    if unknown_ops:
        console.print(f"[yellow]Unknown ops[/yellow]: {len(unknown_ops)}")
    if missing_specs:
        console.print(f"[yellow]Missing specs[/yellow]: {len(missing_specs)}")
    if suggest and report.get("graph", {}).get("suggestions"):
        console.print("Suggestions:")
        for s in report["graph"]["suggestions"]:
            console.print(f"- {s.get('cmd', s.get('type'))}")
@ui_app.command("list")
def ui_list(
    path: str = typer.Option(".", "--path", help="Project path"),
    as_json: bool = typer.Option(False, "--json", help="Output machine-readable JSON"),
    plugins_only: bool = typer.Option(False, "--plugins-only", help="Hide built-in ops (show only Python plugins)"),
):
    """List available UI metadata entries (best-effort)."""
    root = _find_project_root(Path(path))
    p = Project.load(root)
    reg = getattr(p, "ui", None)
    if reg is None:
        if as_json:
            console.print_json(data={"available": False, "items": []})
        else:
            console.print("No UI registry available (this is OK).")
        return
    reg.ensure_loaded()
    items = []
    for op_name, meta in sorted(reg.list().items(), key=lambda kv: kv[0]):
        items.append(meta.model_dump())
    if as_json:
        console.print_json(data={"available": True, "items": items, "provider_errors": [e.__dict__ for e in reg.provider_errors]})
        return
    console.print(f"UI entries: {len(items)}")
    for it in items:
        label = it.get("label") or ""
        cat = it.get("category") or ""
        console.print(f"- {it.get('op')}  [{cat}] {label}")
    if reg.provider_errors:
        console.print("\n[bold yellow]Provider errors:[/]")
        for e in reg.provider_errors:
            console.print(f"- {e.provider}: {e.error}")
@ui_app.command("show")
def ui_show(
    op: str = typer.Argument(..., help="Operator name (dot-path)"),
    path: str = typer.Option(".", "--path", help="Project path"),
):
    """Show UI metadata for a given operator."""
    root = _find_project_root(Path(path))
    p = Project.load(root)
    reg = getattr(p, "ui", None)
    if reg is None:
        console.print("No UI registry available (this is OK).")
        raise typer.Exit(code=2)
    reg.ensure_loaded()
    m = reg.get(op)
    if m is None:
        console.print(f"No UI metadata found for: {op}")
        raise typer.Exit(code=2)
    console.print_json(data=m.model_dump())
@ui_app.command("dev-api")
def ui_dev_api(
    path: str = typer.Option(".", "--path", help="Project path (where blockbus.toml lives)"),
    host: str = typer.Option("127.0.0.1", "--host", help="Bind host"),
    port: int = typer.Option(8765, "--port", help="Bind port"),
    allow_run: bool = typer.Option(False, "--allow-run", help="Enable POST /api/dev/run (dev-only!)"),
    allow_write: bool = typer.Option(True, "--allow-write/--no-write", help="Allow writing runs/<run_id>/ artifacts"),
    cors_origin: str = typer.Option("*", "--cors-origin", help="CORS Allow-Origin (default: *)"),
):
    """Start a tiny dev HTTP API for the UI.
    This is the missing bridge for a browser UI:
    - the UI can POST the current graph to /api/dev/run
    - BlockBus runs it in-process and returns events + output
    Safety:
    - /api/dev/run is disabled unless you pass --allow-run
    - The UI should require an explicit DEV checkbox before calling it
    """
    root = _find_project_root(Path(path))
    from .ui.dev_api import serve_dev_api
    console.print(
        Panel.fit(
            f"Dev API listening on http://{host}:{port}\n"
            f"- ping: GET  /api/dev/ping\n"
            f"- run:  POST /api/dev/run   (enabled: {allow_run})\n\n"
            f"Project: {root}\n"
            f"CORS: {cors_origin}\n",
            title="blockbus ui dev-api",
        )
    )
    serve_dev_api(
        host=host,
        port=port,
        project_path=root,
        allow_run=allow_run,
        allow_write_artifacts=allow_write,
        cors_origin=cors_origin,
        require_header=True, watch=watch,
    )
@ui_app.command("serve")
def ui_serve(
    path: str = typer.Option(".", "--path", help="Project path (where blockbus.toml lives)"),
    host: str = typer.Option("127.0.0.1", "--host", help="Bind host"),
    port: int = typer.Option(5173, "--port", help="Bind port (serves UI + /api/dev/*)") ,
    dist: str = typer.Option("", "--dist", help="Optional dist directory (defaults to packaged static or ui/dist)"),
    allow_run: bool = typer.Option(False, "--allow-run", help="Enable POST /api/dev/run (dev-only!)"),
    allow_write: bool = typer.Option(True, "--allow-write/--no-write", help="Allow writing runs/<run_id>/ artifacts"),
    cors_origin: str = typer.Option("*", "--cors-origin", help="CORS Allow-Origin (default: *)"),
    open_browser: bool = typer.Option(False, "--open/--no-open", help="Open the UI in your default browser"),
    watch: bool = typer.Option(False, "--watch", help="Watch for circuit changes and trigger hot reload"),
):
    """Serve the built UI without npm (single-process: UI + Dev API).
    This is the recommended end-user command on Windows:
    - no Node/NPM required
    - UI served at http://host:port
    - Dev API exposed at /api/dev/* on the same origin
    """
    root = _find_project_root(Path(path))
    from .ui.serve import serve_ui
    dist_dir = Path(dist).resolve() if dist else None
    console.print(
        Panel.fit(
            f"UI listening on http://{host}:{port}\n"
            f"- ping: GET  /api/dev/ping\n"
            f"- run:  POST /api/dev/run   (enabled: {allow_run})\n\n"
            f"Project: {root}\n"
            f"Dist: {dist_dir or '[packaged or ui/dist]'}\n",
            title="blockbus ui serve",
        )
    )
    if open_browser:
        try:
            import threading
            import webbrowser
            url = f"http://{host}:{port}/"
            # Serve blocks; open in a short-lived timer.
            threading.Timer(0.7, lambda: webbrowser.open(url, new=2)).start()
        except Exception:
            pass
    serve_ui(
        host=host,
        port=port,
        project_path=root,
        dist_dir=dist_dir,
        allow_run=allow_run,
        allow_write_artifacts=allow_write,
        cors_origin=cors_origin,
        require_header=True, watch=watch,
    )
@app.command()
def up(
    path: str = typer.Option(".", "--path", help="Project path (where blockbus.toml lives)"),
    host: str = typer.Option("127.0.0.1", "--host", help="Bind host"),
    port: int = typer.Option(5173, "--port", help="Bind port (UI + /api/dev/*)"),
    allow_run: bool = typer.Option(True, "--allow-run/--no-run", help="Enable POST /api/dev/run (dev-only!)"),
    allow_write: bool = typer.Option(True, "--allow-write/--no-write", help="Allow writing runs/<run_id>/ artifacts"),
    cors_origin: str = typer.Option("*", "--cors-origin", help="CORS Allow-Origin (default: *)"),
    open_browser: bool = typer.Option(True, "--open/--no-open", help="Open the UI in your default browser"),
    watch: bool = typer.Option(False, "--watch", help="Watch for circuit changes and trigger hot reload"),
):
    """Start the end-user UI server (no npm) in one command.
    Equivalent to: `blockbus ui serve --allow-run`.
    """
    root = _find_project_root(Path(path))
    from .ui.serve import serve_ui
    console.print(
        Panel.fit(
            f"UI listening on http://{host}:{port}\n"
            f"- ping: GET  /api/dev/ping\n"
            f"- run:  POST /api/dev/run   (enabled: {allow_run})\n\n"
            f"Project: {root}\n",
            title="blockbus up",
        )
    )
    if open_browser:
        try:
            import threading
            import webbrowser
            url = f"http://{host}:{port}/"
            threading.Timer(0.7, lambda: webbrowser.open(url, new=2)).start()
        except Exception:
            pass
    serve_ui(
        host=host,
        port=port,
        project_path=root,
        dist_dir=None,
        allow_run=allow_run,
        allow_write_artifacts=allow_write,
        cors_origin=cors_origin,
        require_header=True, watch=watch,
    )
@ui_app.command("npm-uninstall")
def ui_npm_uninstall(
    path: str = typer.Option(".", "--path", help="Project path (where blockbus.toml lives)"),
    apply: bool = typer.Option(False, "--apply", help="Actually modify files (default: report only)"),
    global_npmrc: bool = typer.Option(False, "--global", help="Also inspect ~/.npmrc"),
):
    """Remove a known internal npm registry config (best-effort uninstaller).
    This helps when `npm install` fails with ECONNRESET because a previous
    internal tooling setup left `.npmrc` pointing to an internal registry.
    """
    root = _find_project_root(Path(path))
    from .ui.npm_doctor import candidate_npmrc_files, uninstall_internal_registry
    paths = candidate_npmrc_files(root)
    if not global_npmrc:
        paths = [p for p in paths if p.name != ".npmrc" or p.parent != Path.home()]
    edits = uninstall_internal_registry(paths, apply=apply)
    rows = []
    for e in edits:
        rows.append(
            {
                "path": str(e.path),
                "exists": e.exists,
                "internal_detected": e.internal_detected,
                "changed": e.changed,
                "backup": str(e.backup_path) if e.backup_path else None,
                "note": e.note,
            }
        )
    console.print_json(data={"ok": True, "apply": apply, "items": rows})
@app.command()
def help(topic: str = typer.Argument("quickstart", help="Topic: quickstart|circuit|prompts|memory|python|cli|pvm|ops")):
    """Show documentation topics.
    Source of truth is the repository `docs/guide/` folder.
    The CLI tries to locate it when running from a source checkout.
    Installed wheels do not bundle the full docs by default.
    """
    mapping = {
        "quickstart": "01_quickstart.md",
        "pvm": "08_pvm_runtime.md",
        "circuit": "02_circuit_dsl.md",
        "prompts": "03_prompts.md",
        "memory": "04_memory.md",
        "python": "05_python_api.md",
        "cli": "06_cli.md",
        "ops": "09_ops_plugins.md",
    }
    fname = mapping.get(topic, mapping["quickstart"])
    try:
        here = Path(__file__).resolve()
        repo = here.parents[2]  # <repo>/src/blockbus/cli.py
        doc_path = repo / "docs" / "guide" / fname
        if doc_path.exists():
            console.print(doc_path.read_text(encoding="utf-8"))
            return
    except Exception:
        pass
    console.print(
        "Docs not found in this installation.\n\n"
        "If you are running from the repository, ensure `docs/guide/` exists.\n"
        "Otherwise, consult the project README or repository documentation."
    )
@app.command("full-help")
def full_help():
    """Print the full docs index (all topics)."""
    for t in ["quickstart", "circuit", "prompts", "memory", "python", "cli", "pvm", "ops"]:
        console.rule(f"{t}")
        help(t)
@ops_app.command("list")
def ops_list(
    path: str = typer.Option(".", "--path", help="Project path"),
    as_json: bool = typer.Option(False, "--json", help="Output machine-readable JSON"),
    plugins_only: bool = typer.Option(False, "--plugins-only", help="Hide built-in ops (show only Python plugins)"),
):
    """List available operators (built-ins + plugins).
    Notes
    -----
    - This reflects *installed/loaded* ops for the project.
    - If an op has an OpSpec, we show whether it was inferred and whether it declares ports.
    """
    root = _find_project_root(Path(path))
    p = Project.load(root)
    ops = p.ops.list() if hasattr(p, "ops") else {}
    if plugins_only:
        ops = {k:v for k,v in ops.items() if getattr(getattr(v,'fn',None), '__module__', '') != 'blockbus.ops.builtins'}
    if as_json:
        payload = []
        for name in sorted(ops.keys()):
            meta = ops[name]
            spec = getattr(meta, "spec", None)
            payload.append(
                {
                    "name": name,
                    "builtin": (getattr(getattr(meta, "fn", None), "__module__", "") == "blockbus.ops.builtins"),
                    "has_spec": bool(spec),
                    "inferred": bool(getattr(spec, "inferred", False)) if spec else False,
                    "summary": str(getattr(spec, "summary", "")) if spec else "",
                    "in_ports": list(getattr(spec, "in_ports", {}).keys()) if spec else [],
                    "out_ports": list(getattr(spec, "out_ports", {}).keys()) if spec else [],
                }
            )
        console.print_json(data=payload)
        return
    for name in sorted(ops.keys()):
        meta = ops[name]
        spec = getattr(meta, "spec", None)
        if not spec:
            console.print(f"{name} [dim](no-spec)[/]")
            continue
        in_ports = list(getattr(spec, "in_ports", {}).keys())
        out_ports = list(getattr(spec, "out_ports", {}).keys())
        tag = "inferred" if getattr(spec, "inferred", False) else "explicit"
        ports = ""
        if in_ports or out_ports:
            ports = f" ports(in={len(in_ports)}, out={len(out_ports)})"
        console.print(f"{name} [dim]({tag}{ports})[/]")
@ops_app.command("spec")
def ops_spec(
    name: str = typer.Argument("", help="Operator name (empty = all)"),
    path: str = typer.Option(".", "--path", help="Project path"),
    out: str = typer.Option("", "--out", help="Write JSON to a file instead of stdout"),
):
    """Print operator spec(s) as JSON."""
    root = _find_project_root(Path(path))
    p = Project.load(root)
    if name:
        meta = p.ops.get_meta(name)
        if not meta or not meta.spec:
            raise typer.Exit(2)
        data = meta.spec.model_dump()
    else:
        data = {k: v.model_dump() for k, v in p.ops.specs().items()}
    if out:
        Path(out).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        console.print(f"Wrote {out}")
    else:
        console.print_json(data=data)
def _spec_to_markdown(name: str, spec: dict) -> str:
    buf = []
    buf.append(f"## `{name}`")
    if spec.get("summary"):
        buf.append("\n" + spec["summary"] + "\n")
    in_ports = spec.get("in_ports") or {}
    out_ports = spec.get("out_ports") or {}
    if isinstance(in_ports, dict) and in_ports:
        buf.append("\n### In ports (message contracts)\n")
        for pname, p in in_ports.items():
            if not isinstance(p, dict):
                continue
            kinds = p.get("kinds") or []
            schemas = p.get("schemas") or []
            summ = p.get("summary") or ""
            buf.append(f"- **{pname}** — kinds={kinds} schemas={schemas}" + (f" — {summ}" if summ else ""))
    if isinstance(out_ports, dict) and out_ports:
        buf.append("\n### Out ports (message contracts)\n")
        for pname, p in out_ports.items():
            if not isinstance(p, dict):
                continue
            kinds = p.get("kinds") or []
            schemas = p.get("schemas") or []
            summ = p.get("summary") or ""
            buf.append(f"- **{pname}** — kinds={kinds} schemas={schemas}" + (f" — {summ}" if summ else ""))
    buf.append("\n### Inputs (JSON Schema)\n")
    buf.append("```json\n" + json.dumps(spec.get("inputs_schema", {}), indent=2, ensure_ascii=False) + "\n```\n")
    buf.append("\n### Outputs (JSON Schema)\n")
    buf.append("```json\n" + json.dumps(spec.get("outputs_schema", {}), indent=2, ensure_ascii=False) + "\n```\n")
    return "\n".join(buf)
@ops_app.command("doc")
def ops_doc(
    path: str = typer.Option(".", "--path", help="Project path"),
    out: str = typer.Option("docs/generated_ops.md", "--out", help="Markdown output path"),
):
    """Generate markdown documentation for installed operators."""
    root = _find_project_root(Path(path))
    p = Project.load(root)
    specs = {k: v.model_dump() for k, v in p.ops.specs().items()}
    content = ["# BlockBus Operators", "", "Generated by `blockbus ops doc`.", ""]
    for name in sorted(specs.keys()):
        content.append(_spec_to_markdown(name, specs[name]))
        content.append("\n")
    out_path = (root / out) if not Path(out).is_absolute() else Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(content), encoding="utf-8")
    console.print(f"Wrote {out_path}")
def _sanitize_def(name: str) -> str:
    return "op_" + "".join(c if c.isalnum() else "_" for c in name)
def _op_body_schema(spec: dict) -> dict:
    inputs = spec.get("inputs_schema") or {}
    props = {}
    required = []
    if inputs.get("type") == "object":
        props.update(inputs.get("properties", {}) or {})
        required = list(inputs.get("required", []) or [])
    props.setdefault("in", {"type": "object", "additionalProperties": True})
    props.setdefault("out", {"type": "object", "additionalProperties": True})
    return {
        "type": "object",
        "properties": props,
        "required": required,
        "additionalProperties": True,
    }
@ops_app.command("schema")
def ops_schema(
    path: str = typer.Option(".", "--path", help="Project path"),
    out: str = typer.Option(".blockbus/ops.schema.json", "--out", help="JSON Schema output path"),
):
    """Generate a JSON Schema for YAML autocomplete (operator steps only)."""
    root = _find_project_root(Path(path))
    p = Project.load(root)
    specs = {k: v.model_dump() for k, v in p.ops.specs().items()}
    defs = {}
    one_of = []
    for name, spec in sorted(specs.items()):
        def_name = _sanitize_def(name)
        defs[def_name] = _op_body_schema(spec)
        one_of.append(
            {
                "type": "object",
                "properties": {name: {"$ref": f"#/$defs/{def_name}"}},
                "required": [name],
                "additionalProperties": False,
            }
        )
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "BlockBus Circuit Step (operators)",
        "$defs": defs,
        "oneOf": one_of or [{"type": "object"}],
    }
    out_path = (root / out) if not Path(out).is_absolute() else Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(schema, indent=2, ensure_ascii=False), encoding="utf-8")
    console.print(f"Wrote {out_path}")
# ---------------------------------------------------------------------------
# Craft (scaffolding)
# ---------------------------------------------------------------------------
@craft_app.command("plugin")
def craft_plugin_cmd(
    name: str = typer.Argument(..., help="Package name (will be normalized)"),
    out_dir: str = typer.Option(".", "--out", help="Output directory"),
    ops: list[str] = typer.Option([], "--op", "--ops", help="Operator names to include (repeatable)") ,
    with_schemas: bool = typer.Option(True, "--schemas/--no-schemas", help="Include a schema pack"),
    with_tools: bool = typer.Option(True, "--tools/--no-tools", help="Include a tool provider"),
    with_ui: bool = typer.Option(True, "--ui/--no-ui", help="Include UI metadata"),
):
    """Create an installable plugin skeleton (ops/schemas/tools/ui)."""
    from .scaffold import craft_plugin
    res = craft_plugin(
        name=name,
        out_dir=Path(out_dir).resolve(),
        ops=ops,
        with_schemas=with_schemas,
        with_tools=with_tools,
        with_ui=with_ui,
    )
    if not res.ok:
        console.print("Craft failed.")
        raise typer.Exit(code=2)
    console.print(Panel.fit(
        f"Package: {res.package}\nRoot: {res.root}\n\n" + "\n".join(f"- {p}" for p in res.created_files) +
        "\n\n" + res.note,
        title="blockbus craft plugin",
    ))
# ---------------------------------------------------------------------------
# Packs (install/enable)
# ---------------------------------------------------------------------------
@packs_registry_app.command("list")
def packs_registry_list(
    path: str = typer.Option(".", "--path", help="Project path"),
    as_json: bool = typer.Option(False, "--json", help="Output JSON"),
):
    """List alias→pip specs from `.blockbus/registry.json` (project-local)."""
    root = _find_project_root(Path(path))
    from .packs.registry_local import load_registry
    reg = load_registry(root)
    if as_json:
        console.print_json(data=reg)
        return
    if not reg:
        console.print("(empty)")
        return
    for k, v in sorted(reg.items()):
        console.print(f"{k} -> {v}")
@packs_registry_app.command("add")
def packs_registry_add(
    alias: str = typer.Argument(..., help="Alias (e.g. webtools)"),
    spec: str = typer.Argument(..., help="pip spec (package name, version, path, URL...)"),
    path: str = typer.Option(".", "--path", help="Project path"),
):
    """Add or update an alias in the project-local registry."""
    root = _find_project_root(Path(path))
    from .packs.registry_local import set_alias
    set_alias(root, alias, spec)
    console.print(f"Saved: {alias} -> {spec}")
@packs_registry_app.command("remove")
def packs_registry_remove(
    alias: str = typer.Argument(..., help="Alias to remove"),
    path: str = typer.Option(".", "--path", help="Project path"),
):
    """Remove an alias from the project-local registry."""
    root = _find_project_root(Path(path))
    from .packs.registry_local import remove_alias
    ok = remove_alias(root, alias)
    console.print(f"Removed: {alias}" if ok else f"Not found: {alias}")
@packs_registry_sources_app.command("list")
def packs_registry_sources_list(
    path: str = typer.Option(".", "--path", help="Project path"),
    as_json: bool = typer.Option(False, "--json", help="Output JSON"),
):
    """List configured registry sources."""
    root = _find_project_root(Path(path))
    from .packs.sources import load_sources
    sources = load_sources(root)
    if as_json:
        console.print_json(data=[s.__dict__ for s in sources])
        return
    if not sources:
        console.print("(no sources)")
        return
    for s in sources:
        console.print(f"{s.source_id}  pri={s.priority}  ttl={s.ttl_seconds}s  uri={s.uri}")
@packs_registry_sources_app.command("add")
def packs_registry_sources_add(
    source_id: str = typer.Argument(..., help="Source id"),
    uri: str = typer.Argument(..., help="File path or URL"),
    path: str = typer.Option(".", "--path", help="Project path"),
    priority: int = typer.Option(100, "--priority", help="Lower = higher precedence"),
    ttl_seconds: int = typer.Option(86400, "--ttl", help="TTL for URL cache"),
):
    """Add/update a registry source."""
    root = _find_project_root(Path(path))
    from .packs.sources import add_source
    add_source(root, source_id, uri, priority=priority, ttl_seconds=ttl_seconds)
    console.print(f"Added source: {source_id}")
@packs_registry_sources_app.command("remove")
def packs_registry_sources_remove(
    source_id: str = typer.Argument(..., help="Source id"),
    path: str = typer.Option(".", "--path", help="Project path"),
):
    """Remove a registry source."""
    root = _find_project_root(Path(path))
    from .packs.sources import remove_source
    remove_source(root, source_id)
    console.print(f"Removed source: {source_id}")
@packs_registry_sources_app.command("refresh")
def packs_registry_sources_refresh(
    source_id: str = typer.Argument(..., help="Source id"),
    path: str = typer.Option(".", "--path", help="Project path"),
    force: bool = typer.Option(False, "--force", help="Ignore cache for URLs"),
):
    """Refresh one source (URL fetch into cache) and show status."""
    root = _find_project_root(Path(path))
    from .packs.sources import load_sources, refresh_source
    src = next((s for s in load_sources(root) if s.source_id == source_id), None)
    if not src:
        console.print(f"Not found: {source_id}")
        raise typer.Exit(code=2)
    _, status = refresh_source(root, src, force=force)
    console.print(status)
@packs_app.command("list")
def packs_list(
    path: str = typer.Option(".", "--path", help="Project path"),
    as_json: bool = typer.Option(False, "--json", help="Output JSON"),
):
    """List discovered pack manifests and whether they are enabled."""
    root = _find_project_root(Path(path))
    data = _load_toml_dict(root)
    allow = _dotted_get_dict(data, "plugins.allow")
    allow_list = [str(x) for x in allow] if isinstance(allow, list) else []
    allow_mode = bool(allow_list)
    from .packs.identity import build_pack_index, canonical_key
    index = build_pack_index()
    allow_dists = {canonical_key(tok, index) for tok in allow_list}
    items = []
    for dist, item in sorted(index.items(), key=lambda kv: kv[0]):
        enabled = (not allow_mode) or (dist in allow_dists)
        # choose a manifest if available
        mf = None
        if item.primary_pack_id and item.primary_pack_id in (item.manifests or {}):
            mf = item.manifests[item.primary_pack_id]
        elif item.manifests:
            mf = next(iter(item.manifests.values()))
        items.append({"dist": dist, "pack_ids": list(item.pack_ids or []), "enabled": bool(enabled), "manifest": (mf.to_obj() if mf else {})})
    if as_json:
        console.print_json(data={"allow": allow_list, "packs": items})
        return
    console.print(f"allowlist mode: {'on' if allow_mode else 'off'}")
    if allow_mode:
        console.print("allow:")
        for x in allow_list:
            console.print(f"- {x}")
    console.print("packs:")
    for it in items:
        mark = "✅" if it["enabled"] else "⛔"
        pids = ",".join(it.get("pack_ids") or [])
        console.print(f"{mark} {it['dist']}  pack_id=\[{pids}\]  ({it['manifest'].get('package','')})")
@packs_app.command("provenance")
def packs_provenance(
    path: str = typer.Option(".", "--path", help="Project path"),
    as_json: bool = typer.Option(False, "--json", help="Output JSON"),
):
    """Show provenance (which dist provides which ops/tools/schemas/ui) for this project."""
    root = _find_project_root(Path(path))
    proj = Project.load(root)
    from .packs.provenance import build_provenance_index

    idx = build_provenance_index(proj)
    if as_json:
        console.print_json(data={"ok": True, "provenance": idx})
        return

    console.print("provenance (dist -> counts):")
    for dist, b in (idx or {}).items():
        ops_n = len((b.get("ops") or []))
        tools_n = len((b.get("tools") or []))
        schemas_n = len((b.get("schemas") or []))
        ui_n = len((b.get("ui") or []))
        label = dist if dist else "(unknown)"
        console.print(f"- {label}: ops={ops_n} tools={tools_n} schemas={schemas_n} ui={ui_n}")


@packs_app.command("install")
def packs_install(
    target: str = typer.Argument(..., help="Alias, package name, or local path"),
    path: str = typer.Option(".", "--path", help="Project path"),
    editable: bool = typer.Option(False, "--editable", help="Install editable (-e) when target is a local path"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Do not call pip; only update allowlist/lock best-effort"),
    yes: bool = typer.Option(False, "--yes", help="Assume yes for capability prompts"),
    enable: bool = typer.Option(True, "--enable/--no-enable", help="Add the plugin id to plugins.allow"),
):
    """Install a pack via pip, then (optionally) enable it for the project."""
    root = _find_project_root(Path(path))
    from .packs.install import install_pack
    res = install_pack(root, target, editable=editable, dry_run=dry_run, yes=yes)
    if not res.ok and "requires consent" in (res.note or "") and not yes and not dry_run:
        if typer.confirm(f"The pack declares risky capabilities. Continue?\n\n{res.note}", default=False):
            res = install_pack(root, target, editable=editable, dry_run=dry_run, yes=True)
    if not res.ok:
        console.print(f"Install failed: {res.note}")
        raise typer.Exit(code=2)
    # Enable via allowlist (prefer canonical dist id).
    if enable:
        data = _load_toml_dict(root)
        allow = _dotted_get_dict(data, "plugins.allow")
        allow_list = [str(x) for x in allow] if isinstance(allow, list) else []
        if res.canonical_id and res.canonical_id not in allow_list:
            allow_list.append(res.canonical_id)
        _dotted_set_dict(data, "plugins.allow", allow_list)
        (root / "blockbus.toml").write_text(_dump_toml(data), encoding="utf-8")
    console.print(
        Panel.fit(
            f"pip: {res.pip_spec}\ncanonical_id: {res.canonical_id}\npack_id: {res.pack_id or '(unknown)'}\nversion: {res.version or '(unknown)'}\n\n"
            f"allowlisted: {'yes' if enable else 'no'}\ndry_run: {dry_run}",
            title="blockbus packs install",
        )
    )
@packs_app.command("enable")
def packs_enable(
    plugin_id: str = typer.Argument(..., help="Dist name or entrypoint name"),
    path: str = typer.Option(".", "--path", help="Project path"),
    yes: bool = typer.Option(False, "--yes", help="Assume yes for capability prompts"),
):
    """Enable a pack for this project (adds to plugins.allow)."""
    root = _find_project_root(Path(path))
    # Canonicalize to dist key when possible.
    from .packs.identity import build_pack_index, canonical_key
    dist = canonical_key(str(plugin_id), build_pack_index())

    # Capabilities gate (best-effort) from lockfile/manifest.
    try:
        from .packs.lock import load_lock
        lock = load_lock(root)
        caps = set(((lock.get("plugins", {}).get(str(dist)) or {}).get("capabilities") or []))
        risky = caps & {"network", "filesystem", "subprocess"}
        if risky and not yes:
            if not typer.confirm(f"Enable plugin '{dist}' with capabilities {sorted(risky)}?", default=False):
                raise typer.Exit(code=2)
    except Exception:
        pass
    data = _load_toml_dict(root)
    allow = _dotted_get_dict(data, "plugins.allow")
    allow_list = [str(x) for x in allow] if isinstance(allow, list) else []
    if dist and dist not in allow_list:
        allow_list.append(str(dist))
    _dotted_set_dict(data, "plugins.allow", allow_list)
    (root / "blockbus.toml").write_text(_dump_toml(data), encoding="utf-8")
    console.print(f"Enabled: {dist}")
@packs_app.command("disable")
def packs_disable(
    plugin_id: str = typer.Argument(..., help="Dist name or entrypoint name"),
    path: str = typer.Option(".", "--path", help="Project path"),
):
    """Disable a pack for this project (removes from plugins.allow)."""
    root = _find_project_root(Path(path))
    data = _load_toml_dict(root)
    allow = _dotted_get_dict(data, "plugins.allow")
    allow_list = [str(x) for x in allow] if isinstance(allow, list) else []
    from .packs.identity import build_pack_index, canonical_key
    dist = canonical_key(str(plugin_id), build_pack_index())
    allow_list = [x for x in allow_list if x != str(dist)]
    _dotted_set_dict(data, "plugins.allow", allow_list)
    (root / "blockbus.toml").write_text(_dump_toml(data), encoding="utf-8")
    console.print(f"Disabled: {dist}")
@packs_app.command("verify")
def packs_verify(
    path: str = typer.Option(".", "--path", help="Project path"),
    as_json: bool = typer.Option(False, "--json", help="Output JSON"),
    enabled_only: bool = typer.Option(True, "--enabled-only/--all", help="Verify only plugins.allow if set"),
    warn_only: bool = typer.Option(False, "--warn-only", help="Exit 0 even if issues are found"),
):
    """Verify installed packs against lockfile (best-effort)."""
    root = _find_project_root(Path(path))
    data = _load_toml_dict(root)
    allow = _dotted_get_dict(data, "plugins.allow")
    allow_list = [str(x) for x in allow] if isinstance(allow, list) else []
    from .packs.verify import verify_packs
    res = verify_packs(root, allow=allow_list if (enabled_only and allow_list) else None)
    if as_json:
        console.print_json(data={"ok": res.ok, "issues": res.issues})
        return
    if not res.issues:
        console.print("OK")
        return
    console.print("Issues:")
    for i in res.issues:
        console.print(f"- {i.get('plugin_id')}: {i.get('kind')} {i.get('detail') or ''}")
    if (not res.ok) and (not warn_only):
        raise typer.Exit(code=1)


@packs_lock_app.command("normalize")
def packs_lock_normalize(
    path: str = typer.Option(".", "--path", help="Project path"),
):
    """Normalize plugins.lock.json keys to canonical dist names (idempotent)."""
    root = _find_project_root(Path(path))
    from .packs.lock import normalize_lock
    lock = normalize_lock(root)
    console.print_json(data={"ok": True, "version": lock.get("version"), "count": len((lock.get("plugins") or {}))})


@packs_lock_app.command("freeze")
def packs_lock_freeze(
    path: str = typer.Option(".", "--path", help="Project path"),
):
    """Regenerate plugins.lock.json from installed packs (best-effort)."""
    root = _find_project_root(Path(path))
    from .packs.lock import freeze_lock
    lock = freeze_lock(root)
    console.print_json(data={"ok": True, "version": lock.get("version"), "count": len((lock.get("plugins") or {}))})


@packs_app.command("allow-normalize")
def packs_allow_normalize(
    path: str = typer.Option(".", "--path", help="Project path"),
):
    """Rewrite plugins.allow tokens to canonical dist names when possible."""
    root = _find_project_root(Path(path))
    data = _load_toml_dict(root)
    allow = _dotted_get_dict(data, "plugins.allow")
    allow_list = [str(x) for x in allow] if isinstance(allow, list) else []
    from .packs.identity import build_pack_index, canonical_key
    index = build_pack_index()
    new_allow = []
    for tok in allow_list:
        d = canonical_key(tok, index)
        if d and d not in new_allow:
            new_allow.append(d)
    _dotted_set_dict(data, "plugins.allow", new_allow)
    (root / "blockbus.toml").write_text(_dump_toml(data), encoding="utf-8")
    console.print_json(data={"ok": True, "before": allow_list, "after": new_allow})
@app.command("install")
def install_alias(
    target: str = typer.Argument(..., help="Alias, package name, or local path"),
    path: str = typer.Option(".", "--path", help="Project path"),
    editable: bool = typer.Option(False, "--editable", help="Install editable (-e) when target is a local path"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Do not call pip; only update allowlist/lock best-effort"),
    yes: bool = typer.Option(False, "--yes", help="Assume yes for capability prompts"),
):
    """Convenience alias for `blockbus packs install`."""
    return packs_install(target=target, path=path, editable=editable, dry_run=dry_run, yes=yes, enable=True)
@catalog_app.command("provenance")
def catalog_provenance(
    project_dir: str = typer.Option(".", "--project", "-p", help="Project directory (where blockbus.toml lives)"),
    as_json: bool = typer.Option(True, "--json/--no-json", help="Output JSON (default: true)"),
):
    """Inspect provenance metadata for the loaded project registries."""
    root = _find_project_root(Path(project_dir))
    proj = Project.load(root)
    from .packs.provenance import build_provenance_index

    idx = build_provenance_index(proj)
    if as_json:
        console.print_json(data={"ok": True, "provenance": idx})
        return
    # Human mode: print expanded lists
    console.print("provenance (expanded):")
    for dist, b in (idx or {}).items():
        label = dist if dist else "(unknown)"
        console.print(f"\n[{label}]")
        for k in ("ops", "tools", "schemas", "ui"):
            xs = b.get(k) or []
            console.print(f"  {k}: {len(xs)}")
            for it in xs[:50]:
                console.print(f"    - {it}")
            if len(xs) > 50:
                console.print(f"    ... (+{len(xs)-50} more)")


@catalog_app.command("export")
def catalog_export(
    project_dir: str = typer.Option(".", "--project", "-p", help="Project directory (where blockbus.toml lives)"),
    out: str = typer.Option("ui_catalog.json", "--out", "-o", help="Output JSON file"),
    pretty: bool = typer.Option(True, "--pretty/--compact", help="Pretty-print JSON (default: pretty)"),
    include_ui: bool = typer.Option(True, "--ui/--no-ui", help="Include optional UI metadata"),
    include_schemas: bool = typer.Option(True, "--schemas/--no-schemas", help="Include known structured schemas"),
):
    """Export a UI-ready catalog (ops/specs/ui/schemas) for a project.
    This is the primary integration point for graphical no-code editors:
    - populate a palette of blocks
    - generate parameter forms from OpSpec JSON Schema
    - display ports/contracts (OpPort)
    - show UI metadata if installed (best-effort)
    """
    root = _find_project_root(Path(project_dir))
    p = Project.load(root)
    from .catalog_ui import build_ui_catalog
    obj = build_ui_catalog(p, include_ui=include_ui, include_schemas=include_schemas)
    out_path = Path(out)
    if not out_path.is_absolute():
        out_path = root / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if pretty:
        out_path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    else:
        out_path.write_text(json.dumps(obj, ensure_ascii=False) + "\n", encoding="utf-8")
    console.print(f"[green]wrote[/green] {out_path}")
if __name__ == "__main__":
    app()