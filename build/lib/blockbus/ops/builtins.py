from __future__ import annotations

"""Built-in operators (discoverable + executable).

BlockBus ships a small set of built-in ops implemented in
:mod:`blockbus.circuit.runtime_execute`.

Why this module exists
----------------------
- UI no-code needs a unified catalog of blocks (built-ins + plugins).
- `blockbus ops list/spec/schema` should reflect built-ins.
- The runtime should be able to execute built-ins through the same operator
  registry mechanism as plugin ops (so the semantics are uniform and testable).

Important
---------
- Built-ins are registered *best-effort* and **do not** override existing ops.
  (A project may intentionally shadow a built-in with a plugin op.)
- Structural lowering ops (`kernel.*`, `flow.*`) are NOT registered here.
"""

from typing import Dict

from .registry import OperatorRegistry, OpMeta
from .spec import OpSpec, OpPort


def builtin_specs() -> Dict[str, OpSpec]:
    """Return a mapping op_name -> OpSpec for built-in ops."""
    return {
        "input.normalize": OpSpec(
            name="input.normalize",
            summary="Normalize `input.text` and set `input.type/value` in state.",
            inputs_schema={"type": "object"},
            outputs_schema={"type": "object"},
            inferred=False,
        ),
        "input.user_text": OpSpec(
            name="input.user_text",
            summary="Set input.text from an explicit user prompt (atomique) and trace data.text/v1.",
            inputs_schema={
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "User prompt text (alias: prompt)."},
                    "prompt": {"type": "string", "description": "Alias of text."},
                },
            },
            outputs_schema={"type": "object", "properties": {"text": {"type": "string"}}},
            out_ports={
                "out": OpPort(
                    name="out",
                    direction="out",
                    kinds=["structured"],
                    schemas=["data.text/v1"],
                    summary="Primary: data.text/v1 carrying the user prompt.",
                )
            },
            inferred=False,
        ),
        "debug.tap": OpSpec(
            name="debug.tap",
            summary="Inspection pass-through: record/emit a tap (debug.tap event) without altering the primary message.",
            inputs_schema={
                "type": "object",
                "properties": {
                    "label": {"type": "string", "description": "Human label for this tap."},
                    "select": {
                        "type": "string",
                        "description": "Selection: primary | port:<name> | schema:<uri> | env:<dotted>",
                    },
                    "show": {
                        "type": "string",
                        "description": "Render: text | wire | payload.<path>",
                    },
                },
            },
            outputs_schema={"type": "object", "properties": {"tap": {"type": "object"}}},
            in_ports={
                "in": OpPort(
                    name="in",
                    direction="in",
                    kinds=["structured"],
                    schemas=["data.text/v1", "llm.output/v1", "tool.result/v1", "memory.op/v1", "error.report/v1"],
                    summary="Pass-through: compatible with common structured messages.",
                )
            },
            out_ports={
                "out": OpPort(
                    name="out",
                    direction="out",
                    kinds=["structured"],
                    schemas=["data.text/v1", "llm.output/v1", "tool.result/v1", "memory.op/v1", "error.report/v1"],
                    summary="Pass-through: does not produce a new primary message; preserves upstream primary.",
                )
            },
            inferred=False,
        ),
        "memory.search": OpSpec(
            name="memory.search",
            summary="Search memory backend and write `memory.context`.",
            inputs_schema={"type": "object"},
            outputs_schema={"type": "object"},
            out_ports={
                "out": OpPort(
                    name="out",
                    direction="out",
                    kinds=["structured"],
                    schemas=["memory.op/v1"],
                    summary="Primary: memory.op/v1 (search trace).",
                ),
                "out.text": OpPort(
                    name="out.text",
                    direction="out",
                    kinds=["structured"],
                    schemas=["data.text/v1"],
                    summary="Aux: extracted text view of memory.context.",
                ),
            },
            inferred=False,
        ),
        "memory.add": OpSpec(
            name="memory.add",
            summary="Append a text entry to memory backend.",
            inputs_schema={"type": "object"},
            outputs_schema={"type": "object"},
            # Often used after an LLM/tool step; allow a port_contract gate to
            # require a structured message before persisting.
            in_ports={
                "in": OpPort(
                    name="in",
                    direction="in",
                    kinds=["structured"],
                    schemas=["llm.output/v1", "tool.result/v1", "error.report/v1"],
                    summary="Accept structured outputs typically worth persisting.",
                )
            },
            inferred=False,
        ),
        "memory.embed_add": OpSpec(
            name="memory.embed_add",
            summary="Add text to local-first vector store (semantic memory).",
            inputs_schema={"type": "object"},
            outputs_schema={"type": "object"},
            in_ports={
                "in": OpPort(
                    name="in",
                    direction="in",
                    kinds=["structured"],
                    schemas=["llm.output/v1", "tool.result/v1"],
                    summary="Accept structured outputs to embed/store.",
                )
            },
            inferred=False,
        ),
        "memory.embed_search": OpSpec(
            name="memory.embed_search",
            summary="Vector search in local-first semantic memory.",
            inputs_schema={"type": "object"},
            outputs_schema={"type": "object"},
            # Can follow an LLM/tool step but also works after input.normalize,
            # so we keep contracts empty and let UI avoid auto-gating.
            inferred=False,
        ),
        "memory.hybrid_search": OpSpec(
            name="memory.hybrid_search",
            summary="Hybrid search combining FTS + vector store (local).",
            inputs_schema={"type": "object"},
            outputs_schema={"type": "object"},
            # See embed_search note.
            inferred=False,
        ),
        "prompt.load": OpSpec(
            name="prompt.load",
            summary="Load a text file into a state variable.",
            inputs_schema={"type": "object"},
            outputs_schema={"type": "object", "properties": {"text": {"type": "string"}}},
            out_ports={
                "out": OpPort(
                    name="out",
                    direction="out",
                    kinds=["structured"],
                    schemas=["data.text/v1"],
                    summary="Text view message (data.text/v1).",
                )
            },
            inferred=False,
        ),
        "prompt.save": OpSpec(
            name="prompt.save",
            summary="Save text to a file path (relative to project root).",
            inputs_schema={"type": "object"},
            outputs_schema={"type": "object"},
            in_ports={
                "in": OpPort(
                    name="in",
                    direction="in",
                    kinds=["structured"],
                    schemas=["data.text/v1", "llm.output/v1"],
                    summary="Accept a text-view message or LLM output (best-effort).",
                )
            },
            inferred=False,
        ),
        "prompt.compose": OpSpec(
            name="prompt.compose",
            summary="Compose a text from parts (env/file/text) with templates.",
            inputs_schema={"type": "object"},
            outputs_schema={"type": "object", "properties": {"text": {"type": "string"}}},
            out_ports={
                "out": OpPort(
                    name="out",
                    direction="out",
                    kinds=["structured"],
                    schemas=["data.text/v1"],
                    summary="Text view message (data.text/v1).",
                )
            },
            inferred=False,
        ),
        "prompt.edit": OpSpec(
            name="prompt.edit",
            summary="Edit text using replacements (find/replace).",
            inputs_schema={"type": "object"},
            outputs_schema={"type": "object", "properties": {"text": {"type": "string"}}},
            out_ports={
                "out": OpPort(
                    name="out",
                    direction="out",
                    kinds=["structured"],
                    schemas=["data.text/v1"],
                    summary="Text view message (data.text/v1).",
                )
            },
            inferred=False,
        ),
        "llm.prompt": OpSpec(
            name="llm.prompt",
            summary="LLM prompt completion (template -> llm.output/v1).",
            inputs_schema={
                "type": "object",
                "properties": {
                    "template": {"type": "string", "description": "Prompt template (supports {{vars}} and $paths)."},
                    "template_file": {"type": "string", "description": "Path to a prompt template file."},
                    "from_env": {"type": "string", "description": "Dotted path to a prompt string (template) in env."},
                    "profile": {"type": "string", "description": "Optional LLM profile name (llm.<name> or <name>)."},
                    "temperature": {"type": "number", "description": "Sampling temperature (overrides profile)."},
                    "max_tokens": {"type": "integer", "description": "Max output tokens (overrides profile)."},
                    "json_mode": {"type": "boolean", "description": "If true, request JSON-ish output when supported."},
                },
            },
            outputs_schema={"type": "object", "properties": {"text": {"type": "string"}, "prompt": {"type": "string"}}},
            in_ports={
                "in": OpPort(
                    name="in",
                    direction="in",
                    kinds=["structured"],
                    schemas=["data.text/v1"],
                    summary="Optionally consume a text-view message via from_env wiring.",
                )
            },
            out_ports={
                "out": OpPort(
                    name="out",
                    direction="out",
                    kinds=["structured"],
                    schemas=["llm.output/v1"],
                    summary="Structured LLM output message.",
                )
            },
            # LLM nodes are producers; they don't require message input.
            inferred=False,
        ),
        "llm.chat": OpSpec(
            name="llm.chat",
            summary="LLM chat completion (messages -> llm.output/v1).",
            inputs_schema={
                "type": "object",
                "properties": {
                    "messages": {
                        "type": "array",
                        "description": "Optional explicit chat messages (list of {role, content}).",
                        "items": {
                            "type": "object",
                            "properties": {
                                "role": {"type": "string"},
                                "content": {"type": "string"},
                            },
                        },
                    },
                    "from_env": {"type": "string", "description": "Dotted path to a messages[] list."},
                    "system": {"type": "string", "description": "System prompt (template-aware)."},
                    "developer": {"type": "string", "description": "Alias of system for compatibility."},
                    "machine": {"type": "string", "description": "Alias of system for compatibility."},
                    "user": {"type": "string", "description": "User prompt (default: $input.text)."},
                    "profile": {"type": "string", "description": "Optional LLM profile name (llm.<name> or <name>)."},
                    "temperature": {"type": "number", "description": "Sampling temperature (overrides profile)."},
                    "max_tokens": {"type": "integer", "description": "Max output tokens (overrides profile)."},
                    "json_mode": {"type": "boolean", "description": "If true, request JSON-ish output when supported."},
                },
            },
            outputs_schema={"type": "object", "properties": {"text": {"type": "string"}}},
            # Commonly used after tools.call; allow UI to add a port_contract gate
            # when the upstream step is tool.result/v1.
            in_ports={
                "in": OpPort(
                    name="in",
                    direction="in",
                    kinds=["structured"],
                    schemas=["tool.result/v1"],
                    summary="Often consumes tool results via state; gate can require tool.result/v1 upstream.",
                )
            },
            out_ports={
                "out": OpPort(
                    name="out",
                    direction="out",
                    kinds=["structured"],
                    schemas=["llm.output/v1"],
                    summary="Structured LLM output message.",
                )
            },
            inferred=False,
        ),
        "tools.call": OpSpec(
            name="tools.call",
            summary="Call a tool from the ToolHub (tool.call/v1 -> tool.result/v1).",
            inputs_schema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Tool name (e.g. web.fetch)."},
                    "profile": {"type": "string", "description": "Optional project tool profile name (tools.profiles.<name>)."},
                    "args": {"type": "object", "description": "Keyword args for the tool."},
                },
            },
            outputs_schema={"type": "object", "properties": {"result": {}}},
            # Intentionally no in_ports: tools.call can be used directly from
            # params/state without requiring a message upstream.
            out_ports={
                "out": OpPort(
                    name="out",
                    direction="out",
                    kinds=["structured"],
                    schemas=[],
                    summary="Primary output message (typed output when available, else tool.result/v1).",
                ),
                "out.result": OpPort(
                    name="out.result",
                    direction="out",
                    kinds=["structured"],
                    schemas=["tool.result/v1"],
                    summary="Stable wrapper tool result message.",
                ),
            },
            inferred=False,
        ),
        "tools.batch": OpSpec(
            name="tools.batch",
            summary="Call multiple tools (batch) and optionally aggregate results into data.json/v1.",
            inputs_schema={
                "type": "object",
                "properties": {
                    "calls": {
                        "type": "array",
                        "description": "List of tool calls: {name, args, profile?, id?}.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "profile": {"type": "string"},
                                "args": {"type": "object"},
                                "id": {"type": "string"},
                            },
                            "required": ["name"],
                        },
                    },
                    "mode": {"type": "string", "enum": ["sequential", "parallel"], "default": "sequential"},
                    "parallel": {"type": "integer", "default": 1, "description": "Max parallel workers when mode=parallel."},
                    "stop_on_error": {"type": "boolean", "default": False},
                    "emit_per_item": {"type": "boolean", "default": True, "description": "Trace tool.call/tool.result per item."},
                    "aggregate": {"type": "boolean", "default": True, "description": "Emit an aggregated data.json/v1 message."},
                    "set_primary": {
                        "type": "string",
                        "enum": ["aggregate", "last_result", "none"],
                        "default": "aggregate",
                        "description": "Which output becomes primary.",
                    },
                    "select_result_path": {"type": "string", "description": "Optional dotted path to extract from each tool.result payload."},
                },
                "required": ["calls"],
            },
            outputs_schema={"type": "object", "properties": {"ok": {"type": "boolean"}, "count": {"type": "integer"}, "items": {"type": "array"}}},
            # Like tools.call, tools.batch can run without an upstream message.
            out_ports={
                "out": OpPort(
                    name="out",
                    direction="out",
                    kinds=["structured"],
                    schemas=["data.json/v1"],
                    summary="Aggregated batch result (data.json/v1) when aggregate=true.",
                ),
                "out.result": OpPort(
                    name="out.result",
                    direction="out",
                    kinds=["structured"],
                    schemas=["tool.result/v1"],
                    summary="Last tool result wrapper (tool.result/v1). Per-item results are also traced on out.result.<id>.",
                ),
            },
            inferred=False,
        ),

        "guards.json_parse": OpSpec(
            name="guards.json_parse",
            summary="Parse JSON from a state path and set ok flag + parsed value.",
            inputs_schema={"type": "object"},
            outputs_schema={"type": "object", "properties": {"ok": {"type": "boolean"}, "json": {}}},
            in_ports={
                "in": OpPort(
                    name="in",
                    direction="in",
                    kinds=["structured"],
                    schemas=["llm.output/v1"],
                    summary="Usually follows an LLM step; gate can require llm.output/v1 upstream.",
                )
            },
            inferred=False,
        ),
        
"output.text": OpSpec(
    name="output.text",
    summary="Sink: set output.text from the current Message M (pass-through).",
    inputs_schema={
        "type": "object",
        "properties": {
            "select": {
                "type": "string",
                "description": "Source to extract from: primary | port:<name> | schema:<uri> | env:<dotted.path>.",
                "default": "primary",
            },
            "default": {"type": "string", "description": "Fallback text if extraction fails.", "default": ""},
        },
    },
    outputs_schema={"type": "object", "properties": {"text": {"type": "string"}}},
    in_ports={
        "in": OpPort(
            name="in",
            direction="in",
            kinds=["structured"],
            schemas=["llm.output/v1", "tool.result/v1", "error.report/v1", "data.text/v1"],
            summary="Consumes a structured message upstream (best-effort).",
        )
    },
    out_ports={
        "out": OpPort(
            name="out",
            direction="out",
            kinds=["structured"],
            schemas=["llm.output/v1", "tool.result/v1", "error.report/v1", "data.text/v1"],
            summary="Pass-through: primary message remains unchanged.",
        )
    },
    inferred=False,
),


"output.json": OpSpec(
    name="output.json",
    summary="Sink: set output.json from the current Message M (pass-through).",
    inputs_schema={
        "type": "object",
        "properties": {
            "select": {
                "type": "string",
                "description": "Source to extract from: primary | port:<name> | schema:<uri> | env:<dotted.path>.",
                "default": "primary",
            },
            "overwrite": {"type": "boolean", "description": "Overwrite an existing output.json (default: false).", "default": False},
            "default": {"description": "Fallback JSON value if extraction fails (default: null)."},
        },
    },
    outputs_schema={"type": "object", "properties": {"value": {}}},
    in_ports={
        "in": OpPort(
            name="in",
            direction="in",
            kinds=["structured"],
            schemas=["data.json/v1", "llm.output/v1", "tool.result/v1", "error.report/v1", "data.text/v1"],
            summary="Consumes a structured message upstream (best-effort).",
        )
    },
    out_ports={
        "out": OpPort(
            name="out",
            direction="out",
            kinds=["structured"],
            schemas=["llm.output/v1", "tool.result/v1", "error.report/v1", "data.text/v1", "data.json/v1"],
            summary="Pass-through: primary message remains unchanged.",
        )
    },
    inferred=False,
),


"block.use": OpSpec(
    name="block.use",
    summary="UI macro: reference a reusable subgraph block (expanded before execution).",
    inputs_schema={
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Block name."},
        },
        "required": ["name"],
    },
    outputs_schema={"type": "object"},
    in_ports={
        "in": OpPort(
            name="in",
            direction="in",
            kinds=["structured"],
            schemas=[],
            summary="Block input ports are provided by the UI (expanded before run).",
        )
    },
    out_ports={
        "out": OpPort(
            name="out",
            direction="out",
            kinds=["structured"],
            schemas=[],
            summary="Block output ports are provided by the UI (expanded before run).",
        )
    },
    inferred=False,
),



        "ingress.merge_text": OpSpec(
            name="ingress.merge_text",
            summary="Fan-in: merge text views from an ingress buffer (filled by ingress.join gates).",
            inputs_schema={
                "type": "object",
                "properties": {
                    "group": {"type": "string", "description": "Ingress group key (default: current node id)."},
                    "order": {"type": "array", "items": {"type": "string"}, "description": "Optional explicit slot order."},
                    "sep": {"type": "string", "description": "Separator between parts (default: \n\n)."},
                    "include_labels": {"type": "boolean", "description": "Prefix parts with [slot] label."},
                    "set_output": {"type": "boolean", "description": "If true (default), also write output.text."},
                    "clear": {"type": "boolean", "description": "If true (default), clear the ingress group after merge."},
                },
            },
            outputs_schema={"type": "object", "properties": {"text": {"type": "string"}}},
            out_ports={
                "out": OpPort(
                    name="out",
                    direction="out",
                    kinds=["structured"],
                    schemas=["data.text/v1"],
                    summary="Merged text view message (data.text/v1).",
                )
            },
            inferred=False,
        ),

        "ingress.merge_json": OpSpec(
            name="ingress.merge_json",
            summary="Fan-in: merge JSON views from an ingress buffer (filled by ingress.join gates).",
            inputs_schema={
                "type": "object",
                "properties": {
                    "group": {"type": "string", "description": "Ingress group key (default: current node id)."},
                    "order": {"type": "array", "items": {"type": "string"}, "description": "Optional explicit slot order."},
                    "mode": {"type": "string", "enum": ["dict", "list", "slots"], "description": "Merge mode (default: dict)."},
                    "set_output": {"type": "boolean", "description": "If true (default), also write output.json."},
                    "clear": {"type": "boolean", "description": "If true (default), clear the ingress group after merge."},
                },
            },
            outputs_schema={"type": "object", "properties": {"value": {}}},
            out_ports={
                "out": OpPort(
                    name="out",
                    direction="out",
                    kinds=["structured"],
                    schemas=["data.json/v1"],
                    summary="Merged JSON view message (data.json/v1).",
                )
            },
            inferred=False,
        ),




        "transduce.to_text": OpSpec(
            name="transduce.to_text",
            summary="Transducer: extract a text view from the current MessageBundle.",
            inputs_schema={
                "type": "object",
                "properties": {
                    "input": {"type": "string", "description": "Optional bundle channel (e.g. out.result). Default: primary."},
                    "set_output": {"type": "boolean", "description": "If true, also write output.text in state."},
                },
            },
            outputs_schema={"type": "object", "properties": {"text": {"type": "string"}}},
            in_ports={
                "in": OpPort(
                    name="in",
                    direction="in",
                    kinds=["structured"],
                    schemas=["llm.output/v1", "tool.result/v1", "error.report/v1", "data.text/v1"],
                    summary="Accept any structured message that can yield a text view.",
                )
            },
            out_ports={
                "out": OpPort(
                    name="out",
                    direction="out",
                    kinds=["structured"],
                    schemas=["data.text/v1"],
                    summary="Text view message (data.text/v1).",
                )
            },
            inferred=False,
        ),

        "transduce.parse_json": OpSpec(
            name="transduce.parse_json",
            summary="Transducer: parse a JSON string from the current MessageBundle into data.json/v1.",
            inputs_schema={
                "type": "object",
                "properties": {
                    "input": {"type": "string", "description": "Optional bundle channel (e.g. out.result). Default: primary."},
                    "on_fail": {"type": "string", "enum": ["error", "empty", "raise"], "description": "Failure behavior."},
                },
            },
            outputs_schema={"type": "object", "properties": {"ok": {"type": "boolean"}, "value": {}}},
            in_ports={
                "in": OpPort(
                    name="in",
                    direction="in",
                    kinds=["structured"],
                    schemas=["data.text/v1", "llm.output/v1", "tool.result/v1"],
                    summary="Accept messages that can yield a JSON string (via text view).",
                )
            },
            out_ports={
                "out": OpPort(
                    name="out",
                    direction="out",
                    kinds=["structured"],
                    schemas=["data.json/v1", "error.report/v1"],
                    summary="Parsed JSON value (data.json/v1) on success, or error.report/v1 on failure.",
                )
            },
            inferred=False,
        ),

        "transduce.extract": OpSpec(
            name="transduce.extract",
            summary="Transducer: extract a value from a MessageBundle and project it into a view (data.text/v1 or data.json/v1).",
            inputs_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Dotted path with optional list indexing (e.g. payload.structured.result.items[0].title). Empty => root."},
                    "as": {"type": "string", "enum": ["data.text/v1", "data.json/v1"], "default": "data.text/v1"},
                    "input": {"type": "string", "description": "Optional bundle selector (e.g. out.result or port:out.result). Default: primary."},
                    "default": {"description": "Fallback value if extraction fails."},
                    "set_primary": {"type": "boolean", "description": "Set produced view message as primary (default: true).", "default": True},
                    "emit_event": {"type": "boolean", "description": "Emit a transduce.extract event (default: true).", "default": True},
                },
            },
            outputs_schema={"type": "object"},
            in_ports={
                "in": OpPort(
                    name="in",
                    direction="in",
                    kinds=["structured"],
                    schemas=["llm.output/v1", "tool.result/v1", "error.report/v1", "data.text/v1", "data.json/v1"],
                    summary="Accept a structured message to extract/project from.",
                )
            },
            out_ports={
                "out": OpPort(
                    name="out",
                    direction="out",
                    kinds=["structured"],
                    schemas=["data.text/v1", "data.json/v1"],
                    summary="Projected view message (data.text/v1 or data.json/v1 depending on params).",
                )
            },
            inferred=False,
        ),

    }


def register_builtin_ops(registry: OperatorRegistry) -> None:
    """Register built-in ops into a registry (best-effort).

    Built-ins are executable implementations in :mod:`blockbus.circuit.runtime_execute`.
    They are registered with origin="builtin" and will NOT override existing ops.
    """
    try:
        from blockbus.circuit import runtime_execute as rt
        builtin_fns = getattr(rt, "BUILTIN_OPS", {}) or {}
    except Exception:
        builtin_fns = {}

    for name, spec in builtin_specs().items():
        if registry.get_meta(name) is not None:
            continue
        fn = builtin_fns.get(name)
        if fn is None:
            # Soft-fail: keep spec discoverable, but do not register an executable fn.
            continue
        meta = OpMeta(name=name, fn=fn, doc=spec.summary or "", spec=spec, origin="builtin", module=getattr(fn, "__module__", None), origin_dist="blockbus", origin_group="builtin", origin_ep_name="")
        registry.register_meta(meta)


def register_builtin_specs(registry: OperatorRegistry) -> None:
    """Backward-compatible alias: register built-ins (spec + execution)."""
    return register_builtin_ops(registry)
