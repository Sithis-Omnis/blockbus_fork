# Source inventory (auto-generated)

This file is generated from the code under `src/`. It is meant to be *exhaustive* and *truthful*.

Status legend:
- **used-static**: referenced from other modules / tests
- **used-internal**: referenced within the same module
- **used-framework**: invoked via decorators / registration (Typer, ops registry, Pydantic validators)
- **maybe-unused**: no static usage found (kept; see black book)
- **special**: dunder methods

## `blockbus`
**File:** `src/blockbus/__init__.py`

BlockBus public API.

## `blockbus.__main__`
**File:** `src/blockbus/__main__.py`

Enable `python -m blockbus ...`.

This is a thin wrapper around the Typer CLI defined in `blockbus.cli`.

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `main` | `()` | **used-static** | name occurrences outside module: 18, tests: 15 |

## `blockbus.adapters`
**File:** `src/blockbus/adapters/__init__.py`

## `blockbus.adapters.llm`
**File:** `src/blockbus/adapters/llm.py`

### Classes

#### `LLMAdapter` — **used-static**

| method | signature | status | notes |
|---|---|---|---|
| `LLMAdapter.complete` | `(self, prompt, *, max_tokens, temperature, json_mode)` | **used-static** | .name occurrences outside module: 6, tests: 0 |
| `LLMAdapter.chat` | `(self, messages, *, max_tokens, temperature, json_mode)` | **used-static** | .name occurrences outside module: 20, tests: 0 |

## `blockbus.adapters.lmstudio`
**File:** `src/blockbus/adapters/lmstudio.py`

### Classes

#### `LMStudioAdapter` — **used-static**

Adapter for LM Studio's local OpenAI-compatible server.

LM Studio typically exposes an OpenAI-compatible API at:
  http://localhost:1234/v1

This adapter is dependency-free (stdlib only).

Notes
-----
- Streaming is not implemented here yet (returns full text).

| method | signature | status | notes |
|---|---|---|---|
| `LMStudioAdapter.__init__` | `(self, model, base_url, api_key)` | **special** |  |
| `LMStudioAdapter._endpoint` | `(self)` | **used-internal** | .name occurrences in module: 1 |
| `LMStudioAdapter._post_json` | `(self, payload)` | **used-static** | .name occurrences outside module: 2, tests: 0 |
| `LMStudioAdapter.complete` | `(self, prompt, *, max_tokens, temperature, json_mode)` | **used-static** | .name occurrences outside module: 6, tests: 0 |
| `LMStudioAdapter.chat` | `(self, messages, *, max_tokens, temperature, json_mode)` | **used-static** | .name occurrences outside module: 19, tests: 0 |

## `blockbus.adapters.ollama`
**File:** `src/blockbus/adapters/ollama.py`

### Classes

#### `OllamaAdapter` — **used-static**

Adapter for a local Ollama server.

Uses Ollama's native HTTP API:
  - POST /api/chat
  - POST /api/generate

Default base_url is the usual Ollama port on localhost.

Notes
-----
- This adapter is intentionally dependency-free (stdlib only).
- Streaming is not implemented here yet (returns full text).

| method | signature | status | notes |
|---|---|---|---|
| `OllamaAdapter.__init__` | `(self, model, base_url)` | **special** |  |
| `OllamaAdapter._post_json` | `(self, path, payload)` | **used-static** | .name occurrences outside module: 1, tests: 0 |
| `OllamaAdapter.complete` | `(self, prompt, *, max_tokens, temperature, json_mode)` | **used-static** | .name occurrences outside module: 6, tests: 0 |
| `OllamaAdapter.chat` | `(self, messages, *, max_tokens, temperature, json_mode)` | **used-static** | .name occurrences outside module: 20, tests: 0 |

## `blockbus.adapters.openai_adapter`
**File:** `src/blockbus/adapters/openai_adapter.py`

### Classes

#### `OpenAIAdapter` — **used-static**

Adapter for OpenAI's API (requires `pip install blockbus[openai]`).

| method | signature | status | notes |
|---|---|---|---|
| `OpenAIAdapter.__init__` | `(self, model)` | **special** |  |
| `OpenAIAdapter.complete` | `(self, prompt, *, max_tokens, temperature, json_mode)` | **used-static** | .name occurrences outside module: 6, tests: 0 |
| `OpenAIAdapter.chat` | `(self, messages, *, max_tokens, temperature, json_mode)` | **used-static** | .name occurrences outside module: 18, tests: 0 |

## `blockbus.adapters.openai_compat`
**File:** `src/blockbus/adapters/openai_compat.py`

### Classes

#### `OpenAICompatibleAdapter` — **used-static**

OpenAI-compatible endpoint adapter (Ollama/LMStudio/vLLM).

Requires the `openai` package. Many compatible endpoints support `chat.completions`.
Some also support `responses`.

| method | signature | status | notes |
|---|---|---|---|
| `OpenAICompatibleAdapter.__init__` | `(self, base_url, api_key, model)` | **special** |  |
| `OpenAICompatibleAdapter.complete` | `(self, prompt, *, max_tokens, temperature, json_mode)` | **used-static** | .name occurrences outside module: 6, tests: 0 |
| `OpenAICompatibleAdapter.chat` | `(self, messages, *, max_tokens, temperature, json_mode)` | **used-static** | .name occurrences outside module: 18, tests: 0 |

## `blockbus.amc`
**File:** `src/blockbus/amc/__init__.py`

## `blockbus.amc.agent`
**File:** `src/blockbus/amc/agent.py`

### Classes

#### `AMC` — **used-static**

Agent Minimal Contraint (AMC): abstract agent quintuplet.

A = (S, C, U, E, P)
  S: state space (here: a dict you control)
  C: constraints (list of functions returning violations)
  U: update function (state transition)
  E: emission function (optional; may produce a message)
  P: ports (declared elsewhere; AMC stays implementation-agnostic)

| method | signature | status | notes |
|---|---|---|---|
| `AMC.check` | `(self, incoming)` | **maybe-unused** | no .name usage found |
| `AMC.update` | `(self, incoming)` | **used-static** | .name occurrences outside module: 11, tests: 0 |
| `AMC.emit` | `(self)` | **used-static** | .name occurrences outside module: 1, tests: 0 |

## `blockbus.amc.families`
**File:** `src/blockbus/amc/families.py`

### Classes

#### `HomeostaticReflex` — **used-static**

HR: keeps certain variables within bounds; can run without LLM.

| method | signature | status | notes |
|---|---|---|---|
| `HomeostaticReflex.__post_init__` | `(self)` | **special** |  |
| `HomeostaticReflex._constraint` | `(state, incoming)` | **maybe-unused** | no .name usage found |

#### `EpistemicProbabilistic` — **used-static**

EP: maintains beliefs with uncertainty. Placeholder for Bayesian/RAG later.

#### `NarrativeDeliberative` — **used-static**

ND: explanation/planning (often via LLM connectors).

#### `SocialStrategic` — **used-static**

SS: theory-of-mind, negotiation, incentives (guarded).

## `blockbus.blocks`
**File:** `src/blockbus/blocks.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `normalize_input` | `()` | **used-static** | name occurrences outside module: 10, tests: 4 |
| `_b` | `(env, ctx)` | **used-internal** | name occurrences in module: 10 |
| `memory_search` | `(scope, k)` | **maybe-unused** | no name usage found |
| `_b` | `(env, ctx)` | **used-internal** | name occurrences in module: 10 |
| `memory_add` | `(scope, text_path)` | **maybe-unused** | no name usage found |
| `_b` | `(env, ctx)` | **used-internal** | name occurrences in module: 10 |
| `llm_prompt` | `(template, *, max_tokens, temperature)` | **maybe-unused** | no name usage found |
| `_b` | `(env, ctx)` | **used-internal** | name occurrences in module: 10 |
| `output_text` | `()` | **used-static** | name occurrences outside module: 4, tests: 0 |
| `_b` | `(env, ctx)` | **used-internal** | name occurrences in module: 10 |

## `blockbus.catalog`
**File:** `src/blockbus/catalog.py`

### Classes

#### `SchemaRegistry` — **used-static**

Registry of `schema_uri -> Pydantic model`.

Core schemas are registered by default. You can register your own payload
schemas to extend the system without changing the runtime.

v28-D1 adds *provenance metadata* (dist/group/entrypoint) for audit/UI.
It is purely informational and must not change semantics.

| method | signature | status | notes |
|---|---|---|---|
| `SchemaRegistry.__init__` | `(self)` | **special** |  |
| `SchemaRegistry.origin_context` | `(self, *, dist, group, ep_name)` | **used-static** | .name occurrences outside module: 3, tests: 0 |
| `SchemaRegistry._current_origin` | `(self)` | **used-static** | .name occurrences outside module: 5, tests: 0 |
| `SchemaRegistry._register_core` | `(self)` | **used-internal** | .name occurrences in module: 1 |
| `SchemaRegistry.register` | `(self, model, *, origin_dist, origin_group, origin_ep_name)` | **used-static** | .name occurrences outside module: 12, tests: 22 |
| `SchemaRegistry.origin_for` | `(self, schema_uri)` | **used-static** | .name occurrences outside module: 5, tests: 0 |
| `SchemaRegistry.knows` | `(self, schema_uri)` | **used-static** | .name occurrences outside module: 1, tests: 0 |
| `SchemaRegistry.list_uris` | `(self)` | **used-static** | .name occurrences outside module: 2, tests: 0 |
| `SchemaRegistry.list_items` | `(self)` | **used-static** | .name occurrences outside module: 1, tests: 0 |
| `SchemaRegistry.model_for` | `(self, schema_uri)` | **used-internal** | .name occurrences in module: 2 |
| `SchemaRegistry.parse_structured` | `(self, obj)` | **maybe-unused** | no .name usage found |
| `SchemaRegistry.validate` | `(self, obj)` | **used-static** | .name occurrences outside module: 4, tests: 1 |
| `SchemaRegistry.validate_or_unknown` | `(self, obj)` | **used-static** | .name occurrences outside module: 2, tests: 0 |
| `SchemaRegistry.load_entrypoints` | `(self, group, *, allow)` | **used-static** | .name occurrences outside module: 3, tests: 0 |

## `blockbus.catalog_ui`
**File:** `src/blockbus/catalog_ui.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_origin_obj` | `(meta)` | **used-internal** | name occurrences in module: 2 |
| `build_ui_catalog` | `(project, *, include_ui, include_schemas)` | **used-static** | name occurrences outside module: 8, tests: 2 |

## `blockbus.chains`
**File:** `src/blockbus/chains/__init__.py`

Chains: configurable 'enchainements' of cognitive stages.

A Chain is higher-level orchestration. It may call the PVM-lite core (compile->verify->execute)
and optionally add Router/Reflexive/Strict/Writer stages.

This keeps the runtime flexible: you can swap chains without changing core components.

## `blockbus.chains._util`
**File:** `src/blockbus/chains/_util.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `act_message` | `(scene, act, sender_id)` | **used-static** | name occurrences outside module: 7, tests: 0 |
| `decision_message` | `(scene, act, reasons, flags)` | **used-static** | name occurrences outside module: 4, tests: 0 |
| `policy_message` | `(scene, policy, sender_id)` | **used-static** | name occurrences outside module: 2, tests: 0 |
| `modulation_message` | `(scene, delta, sender_id)` | **used-static** | name occurrences outside module: 2, tests: 0 |
| `claims_pack_message` | `(scene, pack, sender_id)` | **used-static** | name occurrences outside module: 2, tests: 0 |
| `ask_clarification_act` | `(scene, question)` | **used-static** | name occurrences outside module: 5, tests: 0 |

## `blockbus.chains.base`
**File:** `src/blockbus/chains/base.py`

### Classes

#### `Chain` — **used-static**

A Chain is an 'enchainement' of stages.

It receives (scene, incoming message) and must return at least one user-facing message.
It may append intermediate structured events to scene.trace (recommended for auditability).

| method | signature | status | notes |
|---|---|---|---|
| `Chain.run` | `(self, runner, scene, incoming)` | **used-static** | .name occurrences outside module: 12, tests: 2 |

## `blockbus.chains.pvm_lite`
**File:** `src/blockbus/chains/pvm_lite.py`

### Classes

#### `PvmLiteChain` — **used-static**

Default chain: preflight -> compile -> verify/commit -> execute -> render.

| method | signature | status | notes |
|---|---|---|---|
| `PvmLiteChain.run` | `(self, runner, scene, incoming)` | **used-static** | .name occurrences outside module: 12, tests: 2 |

## `blockbus.chains.rrsw`
**File:** `src/blockbus/chains/rrsw.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_router_prompt` | `(text, current_mode, modulation)` | **used-internal** | name occurrences in module: 2 |
| `_trace_summary_for_writer` | `(scene, limit)` | **used-internal** | name occurrences in module: 3 |
| `_writer_prompt` | `(trace_summary)` | **used-internal** | name occurrences in module: 2 |
| `_trace_summary_for_critic` | `(scene, limit)` | **used-internal** | name occurrences in module: 2 |
| `_strict_prompt` | `(trace_summary)` | **used-internal** | name occurrences in module: 2 |

### Classes

#### `RRSWModels` — **used-internal**

Model config for the RRSW chain.

#### `RRSWChain` — **used-static**

Router -> Reflexive -> (PVM-lite core) -> Strict -> Writer.

Not frozen: you can subclass this chain or replace individual stage methods.

| method | signature | status | notes |
|---|---|---|---|
| `RRSWChain.run` | `(self, runner, scene, incoming)` | **used-static** | .name occurrences outside module: 12, tests: 2 |
| `RRSWChain._stage_preflight` | `(self, runner, scene, incoming)` | **used-internal** | .name occurrences in module: 1 |
| `RRSWChain._stage_router` | `(self, scene, incoming, llm)` | **used-internal** | .name occurrences in module: 1 |
| `RRSWChain._stage_reflexive` | `(self, scene, incoming)` | **used-internal** | .name occurrences in module: 1 |
| `RRSWChain._stage_pvm_core` | `(self, runner, scene, incoming, llm)` | **used-internal** | .name occurrences in module: 1 |
| `RRSWChain._stage_strict` | `(self, scene, llm)` | **used-internal** | .name occurrences in module: 1 |
| `RRSWChain._stage_writer` | `(self, runner, scene, incoming, llm)` | **used-internal** | .name occurrences in module: 2 |

## `blockbus.circuit`
**File:** `src/blockbus/circuit/__init__.py`

## `blockbus.circuit.compile`
**File:** `src/blockbus/circuit/compile.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `compile_circuit` | `(spec)` | **used-static** | name occurrences outside module: 6, tests: 2 |
| `_compile_seq` | `(g, cx, steps)` | **used-internal** | name occurrences in module: 9 |
| `_compile_step` | `(g, cx, step, *, idx)` | **used-internal** | name occurrences in module: 2 |
| `_lower_parallel` | `(g, cx, params)` | **used-internal** | name occurrences in module: 2 |
| `_parse_branch` | `(v)` | **used-internal** | name occurrences in module: 4 |
| `_lower_fanin` | `(g, cx, params)` | **used-internal** | name occurrences in module: 2 |
| `_lower_if` | `(g, cx, params)` | **used-internal** | name occurrences in module: 2 |
| `_lower_while` | `(g, cx, op, params)` | **used-internal** | name occurrences in module: 2 |
| `_lower_repeat` | `(g, cx, params)` | **used-internal** | name occurrences in module: 2 |
| `_lower_foreach` | `(g, cx, params)` | **used-internal** | name occurrences in module: 2 |
| `lower_flow_nodes_in_graph` | `(graph)` | **used-static** | name occurrences outside module: 3, tests: 0 |
| `_parse_branch` | `(v)` | **used-internal** | name occurrences in module: 4 |

### Classes

#### `_CompileCtx` — **used-internal**

| method | signature | status | notes |
|---|---|---|---|
| `_CompileCtx.nid` | `(self, prefix)` | **used-internal** | .name occurrences in module: 25 |

#### `_SpliceCtx` — **used-internal**

| method | signature | status | notes |
|---|---|---|---|
| `_SpliceCtx.nid` | `(self, prefix)` | **used-internal** | .name occurrences in module: 25 |

## `blockbus.circuit.expr`
**File:** `src/blockbus/circuit/expr.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `safe_eval` | `(expr, env)` | **used-static** | name occurrences outside module: 12, tests: 0 |

### Classes

#### `EnvProxy` — **used-internal**

| method | signature | status | notes |
|---|---|---|---|
| `EnvProxy.__init__` | `(self, env, prefix)` | **special** |  |
| `EnvProxy.__getattr__` | `(self, item)` | **special** |  |

## `blockbus.circuit.loader`
**File:** `src/blockbus/circuit/loader.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `load_circuit` | `(path)` | **used-static** | name occurrences outside module: 10, tests: 0 |

### Classes

#### `CircuitSpec` — **used-static**

## `blockbus.circuit.runner`
**File:** `src/blockbus/circuit/runner.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `run_circuit` | `(project, spec, *, input_text, state, env, copy_state, event_sink, return_state, edge_strategy, emit_legacy_edge_fire)` | **used-static** | name occurrences outside module: 9, tests: 8 |
| `run_circuit_async` | `(project, spec, *, input_text, state, env, copy_state, event_sink, return_state, edge_strategy, emit_legacy_edge_fire)` | **used-static** | name occurrences outside module: 4, tests: 0 |

## `blockbus.circuit.runtime_execute`
**File:** `src/blockbus/circuit/runtime_execute.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_trace_message` | `(env, m, *, node_id, channel, make_primary)` | **used-internal** | name occurrences in module: 38 |
| `normalize_input` | `(env)` | **used-static** | name occurrences outside module: 7, tests: 4 |
| `exec_ir_node` | `(node, env, ctx)` | **used-static** | name occurrences outside module: 6, tests: 4 |
| `exec_step` | `(step, env, ctx)` | **used-internal** | name occurrences in module: 9 |
| `_exec_kernel` | `(op, params, env, ctx)` | **used-internal** | name occurrences in module: 2 |
| `_resolve_deep` | `(x, env)` | **used-internal** | name occurrences in module: 4 |
| `_op_custom` | `(name, fn, params, env, ctx)` | **used-internal** | name occurrences in module: 4 |
| `_apply_inout` | `(params, env)` | **used-internal** | name occurrences in module: 2 |
| `_write_out` | `(params, env, produced)` | **used-internal** | name occurrences in module: 2 |
| `_apply_set` | `(mapping, env)` | **used-internal** | name occurrences in module: 2 |
| `_op_memory_search` | `(params, env, ctx)` | **used-internal** | name occurrences in module: 2 |
| `_op_memory_add` | `(params, env, ctx)` | **used-internal** | name occurrences in module: 2 |
| `_op_memory_embed_add` | `(params, env, ctx)` | **used-internal** | name occurrences in module: 2 |
| `_op_memory_embed_search` | `(params, env, ctx)` | **used-internal** | name occurrences in module: 2 |
| `_op_memory_hybrid_search` | `(params, env, ctx)` | **used-internal** | name occurrences in module: 2 |
| `_op_prompt_load` | `(params, env, ctx)` | **used-internal** | name occurrences in module: 2 |
| `_op_prompt_save` | `(params, env, ctx)` | **used-internal** | name occurrences in module: 2 |
| `_op_prompt_compose` | `(params, env, ctx)` | **used-internal** | name occurrences in module: 2 |
| `_op_prompt_edit` | `(params, env, ctx)` | **used-internal** | name occurrences in module: 2 |
| `_op_llm_prompt` | `(params, env, ctx)` | **used-static** | name occurrences outside module: 0, tests: 2 |
| `_op_llm_chat` | `(params, env, ctx)` | **used-static** | name occurrences outside module: 0, tests: 4 |
| `_op_json_parse` | `(params, env, ctx)` | **used-internal** | name occurrences in module: 2 |
| `_extract_text_from_message` | `(m)` | **used-internal** | name occurrences in module: 6 |
| `_select_wire_from_bundle` | `(env, selector)` | **used-internal** | name occurrences in module: 2 |
| `_safe_path_get` | `(root, path)` | **used-internal** | name occurrences in module: 3 |
| `_to_json_compatible` | `(x)` | **used-internal** | name occurrences in module: 10 |
| `_op_transduce_to_text` | `(params, env, ctx)` | **used-internal** | name occurrences in module: 2 |
| `_op_transduce_parse_json` | `(params, env, ctx)` | **used-static** | name occurrences outside module: 0, tests: 2 |
| `_op_transduce_extract` | `(params, env, ctx)` | **used-static** | name occurrences outside module: 0, tests: 2 |
| `_resolve_tool_call` | `(ctx, *, name, profile, args)` | **used-internal** | name occurrences in module: 2 |
| `_op_tools_batch` | `(params, env, ctx)` | **used-static** | name occurrences outside module: 0, tests: 6 |
| `_one_call` | `(idx, c)` | **used-internal** | name occurrences in module: 3 |
| `_op_tools_call` | `(params, env, ctx)` | **used-static** | name occurrences outside module: 0, tests: 1 |
| `_op_input_normalize` | `(params, env, ctx)` | **used-internal** | name occurrences in module: 2 |
| `_op_input_user_text` | `(params, env, ctx)` | **used-internal** | name occurrences in module: 2 |
| `_emit_event` | `(env, ev)` | **used-internal** | name occurrences in module: 11 |
| `_op_debug_tap` | `(params, env, ctx)` | **used-internal** | name occurrences in module: 2 |
| `_msg_from_wire` | `(w)` | **used-internal** | name occurrences in module: 11 |
| `_op_output_text` | `(params, env, ctx)` | **used-internal** | name occurrences in module: 2 |
| `_msg_from_wire` | `(w)` | **used-internal** | name occurrences in module: 11 |
| `_op_output_json` | `(params, env, ctx)` | **used-static** | name occurrences outside module: 0, tests: 5 |
| `_msg_from_wire` | `(w)` | **used-internal** | name occurrences in module: 11 |
| `_op_ingress_merge_text` | `(params, env, ctx)` | **used-internal** | name occurrences in module: 2 |
| `_op_ingress_merge_json` | `(params, env, ctx)` | **used-internal** | name occurrences in module: 2 |
| `_msg_from_wire` | `(w)` | **used-internal** | name occurrences in module: 11 |
| `_extract_json_from_message` | `(m)` | **used-internal** | name occurrences in module: 2 |
| `_exec_flow` | `(op, params, env, ctx)` | **used-internal** | name occurrences in module: 2 |

## `blockbus.circuit.template`
**File:** `src/blockbus/circuit/template.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `render_template` | `(s, env)` | **used-static** | name occurrences outside module: 7, tests: 0 |
| `repl` | `(m)` | **used-internal** | name occurrences in module: 2 |
| `resolve_value` | `(v, env)` | **used-static** | name occurrences outside module: 10, tests: 0 |

## `blockbus.cli`
**File:** `src/blockbus/cli.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_issues_to_json` | `(issues)` | **used-internal** | name occurrences in module: 2 |
| `_find_project_root` | `(path)` | **used-internal** | name occurrences in module: 46 |
| `_load_toml_dict` | `(root)` | **used-internal** | name occurrences in module: 16 |
| `_parse_value` | `(s)` | **used-internal** | name occurrences in module: 2 |
| `_dotted_set_dict` | `(d, path, value)` | **used-internal** | name occurrences in module: 8 |
| `_dotted_get_dict` | `(d, path)` | **used-internal** | name occurrences in module: 11 |
| `_toml_quote` | `(s)` | **used-internal** | name occurrences in module: 4 |
| `_toml_value` | `(v)` | **used-internal** | name occurrences in module: 4 |
| `_dump_toml` | `(data)` | **used-internal** | name occurrences in module: 10 |
| `write_table` | `(prefix, table)` | **used-internal** | name occurrences in module: 3 |
| `init` | `(path, name, provider, model, base_url, venv, git, ui)` | **used-static** | name occurrences outside module: 14, tests: 20 |
| `quickstart` | `()` | **used-internal** | name occurrences in module: 9 |
| `config_get` | `(key, path, as_json)` | **used-framework** | decorators: config_app.command |
| `config_set` | `(key, value, path)` | **used-framework** | decorators: config_app.command |
| `config_llm_profiles` | `(path, as_json)` | **used-framework** | decorators: config_app.command |
| `config_llm_set_default` | `(name, path)` | **used-framework** | decorators: config_app.command |
| `_normalize_profile_name` | `(name)` | **used-internal** | name occurrences in module: 7 |
| `llm_list` | `(path, as_json)` | **used-framework** | decorators: llm_app.command |
| `llm_show` | `(name, path)` | **used-framework** | decorators: llm_app.command |
| `llm_create` | `(name, provider, model, base_url, api_key_env, temperature, max_output_tokens, set_default, path)` | **used-framework** | decorators: llm_app.command |
| `llm_delete` | `(name, path)` | **used-framework** | decorators: llm_app.command |
| `llm_set_default` | `(name, path)` | **used-framework** | decorators: llm_app.command |
| `secrets_set` | `(name, value, path)` | **used-framework** | decorators: secrets_app.command |
| `run` | `(circuit, input, path, events, export, run_id, graph_out, state_out, include_ui, async_mode, edge_strategy, emit_legacy_edge_fire)` | **used-static** | name occurrences outside module: 46, tests: 2 |
| `graph_run` | `(graph, input, path, events, export, run_id, graph_out, state_out, include_ui, async_mode, edge_strategy, emit_legacy_edge_fire)` | **used-framework** | decorators: graph_app.command |
| `graph_validate` | `(graph, path, strict, suggest, out, as_json)` | **used-framework** | decorators: graph_app.command |
| `graph_doctor` | `(graph, path, out, as_json, suggest, craft_local, craft_module, craft_plugin_out, craft_plugin_name, autofix, autofix_out, autofix_add_gates, autofix_gate_mode, suggest_links, suggest_links_max_chain, suggest_links_limit, autofix_links, autofix_links_max_add, autofix_links_out)` | **used-framework** | decorators: graph_app.command |
| `_out_ports` | `(op)` | **used-internal** | name occurrences in module: 4 |
| `_in_ports` | `(op)` | **used-internal** | name occurrences in module: 4 |
| `llm_test` | `(path, profile, prompt, max_tokens)` | **used-framework** | decorators: llm_app.command |
| `chat` | `(path, circuit, profile)` | **used-static** | name occurrences outside module: 48, tests: 3 |
| `doctor` | `(path, graph, circuit, out, as_json, suggest, craft_local, craft_module, craft_plugin_out, craft_plugin_name, autofix, autofix_out, autofix_add_gates, autofix_gate_mode)` | **used-static** | name occurrences outside module: 4, tests: 1 |
| `_out_ports` | `(op)` | **used-internal** | name occurrences in module: 4 |
| `_in_ports` | `(op)` | **used-internal** | name occurrences in module: 4 |
| `ui_list` | `(path, as_json, plugins_only)` | **used-framework** | decorators: ui_app.command |
| `ui_show` | `(op, path)` | **used-framework** | decorators: ui_app.command |
| `ui_dev_api` | `(path, host, port, allow_run, allow_write, cors_origin)` | **used-framework** | decorators: ui_app.command |
| `ui_serve` | `(path, host, port, dist, allow_run, allow_write, cors_origin, open_browser)` | **used-framework** | decorators: ui_app.command |
| `up` | `(path, host, port, allow_run, allow_write, cors_origin, open_browser)` | **used-static** | name occurrences outside module: 1, tests: 0 |
| `ui_npm_uninstall` | `(path, apply, global_npmrc)` | **used-framework** | decorators: ui_app.command |
| `help` | `(topic)` | **used-internal** | name occurrences in module: 224 |
| `full_help` | `()` | **used-framework** | decorators: app.command |
| `ops_list` | `(path, as_json, plugins_only)` | **used-static** | name occurrences outside module: 6, tests: 0 |
| `ops_spec` | `(name, path, out)` | **used-framework** | decorators: ops_app.command |
| `_spec_to_markdown` | `(name, spec)` | **used-internal** | name occurrences in module: 2 |
| `ops_doc` | `(path, out)` | **used-framework** | decorators: ops_app.command |
| `_sanitize_def` | `(name)` | **used-internal** | name occurrences in module: 2 |
| `_op_body_schema` | `(spec)` | **used-internal** | name occurrences in module: 2 |
| `ops_schema` | `(path, out)` | **used-framework** | decorators: ops_app.command |
| `craft_plugin_cmd` | `(name, out_dir, ops, with_schemas, with_tools, with_ui)` | **used-framework** | decorators: craft_app.command |
| `packs_registry_list` | `(path, as_json)` | **used-framework** | decorators: packs_registry_app.command |
| `packs_registry_add` | `(alias, spec, path)` | **used-framework** | decorators: packs_registry_app.command |
| `packs_registry_remove` | `(alias, path)` | **used-framework** | decorators: packs_registry_app.command |
| `packs_registry_sources_list` | `(path, as_json)` | **used-framework** | decorators: packs_registry_sources_app.command |
| `packs_registry_sources_add` | `(source_id, uri, path, priority, ttl_seconds)` | **used-framework** | decorators: packs_registry_sources_app.command |
| `packs_registry_sources_remove` | `(source_id, path)` | **used-framework** | decorators: packs_registry_sources_app.command |
| `packs_registry_sources_refresh` | `(source_id, path, force)` | **used-framework** | decorators: packs_registry_sources_app.command |
| `packs_list` | `(path, as_json)` | **used-framework** | decorators: packs_app.command |
| `packs_provenance` | `(path, as_json)` | **used-framework** | decorators: packs_app.command |
| `packs_install` | `(target, path, editable, dry_run, yes, enable)` | **used-internal** | name occurrences in module: 2 |
| `packs_enable` | `(plugin_id, path, yes)` | **used-framework** | decorators: packs_app.command |
| `packs_disable` | `(plugin_id, path)` | **used-framework** | decorators: packs_app.command |
| `packs_verify` | `(path, as_json, enabled_only, warn_only)` | **used-framework** | decorators: packs_app.command |
| `packs_lock_normalize` | `(path)` | **used-framework** | decorators: packs_lock_app.command |
| `packs_lock_freeze` | `(path)` | **used-framework** | decorators: packs_lock_app.command |
| `packs_allow_normalize` | `(path)` | **used-framework** | decorators: packs_app.command |
| `install_alias` | `(target, path, editable, dry_run, yes)` | **used-framework** | decorators: app.command |
| `catalog_provenance` | `(project_dir, as_json)` | **used-framework** | decorators: catalog_app.command |
| `catalog_export` | `(project_dir, out, pretty, include_ui, include_schemas)` | **used-framework** | decorators: catalog_app.command |

## `blockbus.config`
**File:** `src/blockbus/config.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `detect_openai_key` | `()` | **maybe-unused** | no name usage found |

### Classes

#### `LLMConfig` — **used-static**

#### `MemoryConfig` — **used-static**

#### `OpsConfig` — **used-internal**

#### `RuntimeConfig` — **used-internal**

#### `ProjectConfig` — **used-static**

| method | signature | status | notes |
|---|---|---|---|
| `ProjectConfig.from_dict` | `(d)` | **used-internal** | .name occurrences in module: 1 |
| `ProjectConfig.to_toml` | `(self)` | **used-internal** | .name occurrences in module: 1 |
| `ProjectConfig.q` | `(s)` | **maybe-unused** | no .name usage found |
| `ProjectConfig.load` | `(cls, root)` | **used-static** | .name occurrences outside module: 40, tests: 6 |
| `ProjectConfig.save` | `(self, root)` | **used-static** | .name occurrences outside module: 7, tests: 0 |

## `blockbus.connectors`
**File:** `src/blockbus/connectors/__init__.py`

## `blockbus.connectors.base`
**File:** `src/blockbus/connectors/base.py`

### Classes

#### `ConnectorMeta` — **used-static**

#### `ConnectorResult` — **used-static**

#### `Connector` — **maybe-unused**

A connector is a typed morphism between message spaces with optional state side-effects.

| method | signature | status | notes |
|---|---|---|---|
| `Connector.handle` | `(self, scene, m)` | **used-static** | .name occurrences outside module: 4, tests: 0 |

## `blockbus.connectors.preflight`
**File:** `src/blockbus/connectors/preflight.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_make_error` | `(scene, code, msg)` | **used-internal** | name occurrences in module: 3 |

### Classes

#### `PreflightValidator` — **used-static**

Soft preflight: validate Message M shape and registered schema.

In soft mode, we do NOT raise: we return an error.report/v1 message.

| method | signature | status | notes |
|---|---|---|---|
| `PreflightValidator.handle` | `(self, scene, m)` | **used-static** | .name occurrences outside module: 4, tests: 0 |

## `blockbus.connectors.repair`
**File:** `src/blockbus/connectors/repair.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_clarify_from_error` | `(m)` | **used-internal** | name occurrences in module: 2 |

### Classes

#### `RepairRouter` — **used-static**

Turn soft errors into repair actions.

Default behavior:
- emit the error report (for trace)
- emit a clarification question to the user

| method | signature | status | notes |
|---|---|---|---|
| `RepairRouter.handle` | `(self, scene, m)` | **used-static** | .name occurrences outside module: 4, tests: 0 |

## `blockbus.core`
**File:** `src/blockbus/core/__init__.py`

Blockbus core (stable surface).

This package hosts the minimal, long-lived abstractions that power both:
- Regime 1 (no-code YAML circuits + CLI)
- Regime 2 (Python library / programmatic orchestration)

The current repository still contains legacy runners; the goal is to route
those frontends through a single kernel over time.

## `blockbus.core.kernel`
**File:** `src/blockbus/core/kernel.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_utc_iso` | `()` | **used-static** | name occurrences outside module: 3, tests: 0 |

### Classes

#### `KernelError` — **used-static**

#### `KernelStats` — **used-internal**

#### `RuntimeKernel` — **used-static**

| method | signature | status | notes |
|---|---|---|---|
| `RuntimeKernel.__init__` | `(self, *, eval_when, eval_edge, event_sink, stuck_is_error, edge_strategy, emit_legacy_edge_fire)` | **special** |  |
| `RuntimeKernel.run` | `(self, graph, *, state, env, ctx, execute_node, start, max_steps)` | **used-static** | .name occurrences outside module: 12, tests: 2 |
| `RuntimeKernel.run_async` | `(self, graph, *, state, env, ctx, execute_node, start, max_steps)` | **used-static** | .name occurrences outside module: 4, tests: 0 |
| `RuntimeKernel._coerce_state` | `(self, *, state, env)` | **used-internal** | .name occurrences in module: 2 |
| `RuntimeKernel._remember_last` | `(self, st, *, node_id, op, result)` | **used-internal** | .name occurrences in module: 4 |
| `RuntimeKernel._pick_next` | `(self, graph, node_id, st, ctx)` | **used-internal** | .name occurrences in module: 2 |
| `RuntimeKernel._pick_next_many` | `(self, graph, node_id, st, ctx)` | **used-internal** | .name occurrences in module: 3 |
| `RuntimeKernel._emit` | `(self, st, ctx, event)` | **used-internal** | .name occurrences in module: 11 |
| `RuntimeKernel._when_ok` | `(self, edge, st)` | **used-internal** | .name occurrences in module: 1 |
| `RuntimeKernel._gate_eval` | `(self, graph, edge, st, ctx)` | **used-internal** | .name occurrences in module: 1 |

## `blockbus.core.state`
**File:** `src/blockbus/core/state.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `unwrap_project` | `(ctx)` | **maybe-unused** | no name usage found |

### Classes

#### `RunState` — **used-static**

Mutable run state.

Behaves like a dict but ensures common namespaces exist.

Note: this class deliberately does **not** deep-copy. It is a thin wrapper.

| method | signature | status | notes |
|---|---|---|---|
| `RunState.__init__` | `(self, initial, *, ensure_namespaces)` | **special** |  |
| `RunState.__getitem__` | `(self, key)` | **special** |  |
| `RunState.__setitem__` | `(self, key, value)` | **special** |  |
| `RunState.__delitem__` | `(self, key)` | **special** |  |
| `RunState.__iter__` | `(self)` | **special** |  |
| `RunState.__len__` | `(self)` | **special** |  |
| `RunState.ensure` | `(self)` | **used-static** | .name occurrences outside module: 1, tests: 0 |
| `RunState.as_dict` | `(self)` | **used-static** | .name occurrences outside module: 12, tests: 0 |
| `RunState.bb` | `(self)` | **used-static** | .name occurrences outside module: 19, tests: 0 |

#### `RunContext` — **used-static**

Optional execution context wrapper.

| method | signature | status | notes |
|---|---|---|---|
| `RunContext.emit` | `(self, event)` | **used-internal** | .name occurrences in module: 1 |
| `RunContext.stream` | `(self, event_type, **fields)` | **maybe-unused** | no .name usage found |

## `blockbus.drivers`
**File:** `src/blockbus/drivers/__init__.py`

Execution drivers (timers, queues, webhooks, etc.).

## `blockbus.drivers.ticker`
**File:** `src/blockbus/drivers/ticker.py`

### Classes

#### `TickerDriver` — **used-static**

Run a graph periodically.

This is intentionally tiny: the driver handles *when* to run,
the graph handles *what* to do.

| method | signature | status | notes |
|---|---|---|---|
| `TickerDriver.run` | `(self, *, kernel, graph, env_factory, ctx, execute_node, start)` | **used-static** | .name occurrences outside module: 11, tests: 2 |

## `blockbus.dsl`
**File:** `src/blockbus/dsl/__init__.py`

Code-first DSL (Regime 2) for building BlockBus graphs.

## `blockbus.dsl.builder`
**File:** `src/blockbus/dsl/builder.py`

### Classes

#### `NodeRef` — **used-static**

Lightweight handle returned by Builder.op().

| method | signature | status | notes |
|---|---|---|---|
| `NodeRef.__str__` | `(self)` | **special** |  |

#### `Builder` — **used-static**

Code-first circuit builder (Regime 2).

The Builder constructs a :class:`~blockbus.ir.graph.CognitiveGraph` (nodes + edges)
that can be executed by :class:`~blockbus.core.kernel.RuntimeKernel`.

It does **not** own tools/LLMs/memory — those live in your host app or Project.

| method | signature | status | notes |
|---|---|---|---|
| `Builder.__init__` | `(self, *, name)` | **special** |  |
| `Builder.op` | `(self, op, **params)` | **used-static** | .name occurrences outside module: 34, tests: 9 |
| `Builder.node` | `(self, node_id, op, **params)` | **used-static** | .name occurrences outside module: 8, tests: 0 |
| `Builder.edge` | `(self, src, dst, *, when, gate, out, into, src_port, dst_port)` | **used-static** | .name occurrences outside module: 5, tests: 2 |
| `Builder.entry` | `(self, node)` | **used-static** | .name occurrences outside module: 19, tests: 7 |
| `Builder.build` | `(self, *, entry)` | **used-static** | .name occurrences outside module: 0, tests: 1 |
| `Builder._new_id` | `(self)` | **used-internal** | .name occurrences in module: 1 |

## `blockbus.dsl.cond`
**File:** `src/blockbus/dsl/cond.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_lit` | `(x)` | **used-internal** | name occurrences in module: 2 |

### Classes

#### `PathExpr` — **used-static**

Represents a dotted env path, e.g. vars.db_ok or output.text.

Rendered into the safe expression language used by blockbus.circuit.expr.safe_eval.

| method | signature | status | notes |
|---|---|---|---|
| `PathExpr.__getattr__` | `(self, item)` | **special** |  |
| `PathExpr._cmp` | `(self, op, other)` | **used-internal** | .name occurrences in module: 6 |
| `PathExpr.__eq__` | `(self, other)` | **special** |  |
| `PathExpr.__ne__` | `(self, other)` | **special** |  |
| `PathExpr.__lt__` | `(self, other)` | **special** |  |
| `PathExpr.__le__` | `(self, other)` | **special** |  |
| `PathExpr.__gt__` | `(self, other)` | **special** |  |
| `PathExpr.__ge__` | `(self, other)` | **special** |  |

#### `Cond` — **used-static**

A boolean condition rendered as a safe expression string.

| method | signature | status | notes |
|---|---|---|---|
| `Cond.__and__` | `(self, other)` | **special** |  |
| `Cond.__or__` | `(self, other)` | **special** |  |
| `Cond.__invert__` | `(self)` | **special** |  |
| `Cond.__str__` | `(self)` | **special** |  |

#### `_Root` — **used-internal**

| method | signature | status | notes |
|---|---|---|---|
| `_Root.__init__` | `(self, name)` | **special** |  |
| `_Root.__getattr__` | `(self, item)` | **special** |  |

#### `E` — **used-static**

Expression roots for conditions.

Example:
    from blockbus.dsl import E
    when = (E.vars.db_ok == True) & (E.vars.loop_i < 10)

## `blockbus.gates`
**File:** `src/blockbus/gates.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_allow_on` | `(mode)` | **used-internal** | name occurrences in module: 9 |
| `_extract_last_message` | `(state)` | **used-internal** | name occurrences in module: 4 |
| `_select_message_by_port` | `(state, port_name)` | **used-internal** | name occurrences in module: 3 |
| `_extract_messages` | `(state, gate)` | **used-internal** | name occurrences in module: 4 |
| `_set_primary` | `(state, m, *, port)` | **used-internal** | name occurrences in module: 4 |
| `_match_message` | `(m, *, kinds, schemas)` | **used-internal** | name occurrences in module: 6 |
| `_emit_gate_event` | `(state, etype, details)` | **used-internal** | name occurrences in module: 5 |
| `_repair_llm_allowed` | `(ctx, *, schema)` | **used-internal** | name occurrences in module: 3 |
| `_remember_message` | `(state, m)` | **used-internal** | name occurrences in module: 3 |
| `_repair_mode_from_gate` | `(gate)` | **used-internal** | name occurrences in module: 3 |
| `_repair_llm_enabled` | `(gate)` | **used-internal** | name occurrences in module: 3 |
| `_as_str_list` | `(x)` | **used-internal** | name occurrences in module: 10 |
| `eval_gate` | `(gate, state, *, evaluator, ctx, edge_info)` | **used-static** | name occurrences outside module: 2, tests: 3 |

### Classes

#### `GateResult` — **used-static**

## `blockbus.ir`
**File:** `src/blockbus/ir/__init__.py`

## `blockbus.ir.autofix`
**File:** `src/blockbus/ir/autofix.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_single_key` | `(d)` | **used-internal** | name occurrences in module: 3 |
| `autofix_ports` | `(g, *, get_out_ports, get_in_ports, add_port_contract_gate, port_contract_mode)` | **used-static** | name occurrences outside module: 4, tests: 0 |

## `blockbus.ir.export`
**File:** `src/blockbus/ir/export.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `graph_to_dict` | `(g)` | **used-static** | name occurrences outside module: 11, tests: 0 |
| `graph_from_dict` | `(obj)` | **used-static** | name occurrences outside module: 12, tests: 0 |

## `blockbus.ir.graph`
**File:** `src/blockbus/ir/graph.py`

### Classes

#### `IRNode` — **used-static**

| method | signature | status | notes |
|---|---|---|---|
| `IRNode.__init__` | `(self, node_id, op, *, opcode, params, **_)` | **special** |  |
| `IRNode.opcode` | `(self)` | **maybe-unused** | no .name usage found |
| `IRNode.opcode` | `(self, v)` | **maybe-unused** | no .name usage found |

#### `IREdge` — **used-static**

| method | signature | status | notes |
|---|---|---|---|
| `IREdge.__init__` | `(self, src, dst, when, gate, *, condition, src_port, dst_port, out, into, **_)` | **special** |  |
| `IREdge.condition` | `(self)` | **maybe-unused** | no .name usage found |
| `IREdge.condition` | `(self, v)` | **maybe-unused** | no .name usage found |

#### `CognitiveGraph` — **used-static**

A directed graph of IRNode and IREdge.

| method | signature | status | notes |
|---|---|---|---|
| `CognitiveGraph.add_node` | `(self, node)` | **used-static** | .name occurrences outside module: 27, tests: 23 |
| `CognitiveGraph.add_edge` | `(self, edge)` | **used-static** | .name occurrences outside module: 33, tests: 14 |
| `CognitiveGraph.next_edges` | `(self, current_id)` | **maybe-unused** | no .name usage found |

## `blockbus.ir.link_suggest`
**File:** `src/blockbus/ir/link_suggest.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_schema_overlap` | `(a, b)` | **used-internal** | name occurrences in module: 10 |
| `_is_view_schema` | `(s)` | **used-internal** | name occurrences in module: 4 |
| `_has_view_overlap` | `(a, b)` | **maybe-unused** | no name usage found |
| `_tool_name_from_params` | `(project, params)` | **used-internal** | name occurrences in module: 3 |
| `_schemas_for_tool_output` | `(project, tool_name, port)` | **used-internal** | name occurrences in module: 2 |
| `find_output` | `(nm)` | **used-internal** | name occurrences in module: 3 |
| `_schemas_for_out_port` | `(project, node, port)` | **used-internal** | name occurrences in module: 2 |
| `_schemas_for_in_port` | `(project, node, port)` | **used-internal** | name occurrences in module: 2 |
| `_transducers` | `(project)` | **used-internal** | name occurrences in module: 2 |
| `_find_chain` | `(start, goal, trans, max_hops)` | **maybe-unused** | no name usage found |
| `key` | `(s, depth)` | **used-static** | name occurrences outside module: 71, tests: 3 |
| `_enumerate_chains` | `(start, goal, trans, max_hops)` | **used-internal** | name occurrences in module: 2 |
| `_score_chain` | `(chain, final_overlap)` | **used-internal** | name occurrences in module: 2 |
| `suggest_links` | `(project, graph, *, max_chain, direct_only, limit)` | **used-static** | name occurrences outside module: 5, tests: 5 |
| `_normalize_gate_mode` | `(mode)` | **used-internal** | name occurrences in module: 2 |
| `apply_link_suggestions` | `(project, graph, suggestions, *, max_add, add_gates, gate_mode)` | **used-static** | name occurrences outside module: 2, tests: 4 |
| `alloc` | `(prefix)` | **used-internal** | name occurrences in module: 2 |

### Classes

#### `LinkSuggestion` — **used-internal**

## `blockbus.ir.validate`
**File:** `src/blockbus/ir/validate.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_is_structural_op` | `(op)` | **used-internal** | name occurrences in module: 2 |
| `_gate_type` | `(gate)` | **used-internal** | name occurrences in module: 3 |
| `validate_graph` | `(project, graph, *, mode, include_suggestions, max_suggestions)` | **used-static** | name occurrences outside module: 8, tests: 6 |
| `_spec_for` | `(op)` | **used-internal** | name occurrences in module: 3 |

### Classes

#### `GraphIssue` — **used-static**

## `blockbus.macroblocks`
**File:** `src/blockbus/macroblocks.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `load_blocks_from_project_root` | `(root)` | **used-static** | name occurrences outside module: 11, tests: 0 |
| `_load_json` | `(path)` | **used-internal** | name occurrences in module: 3 |
| `merge_blocks` | `(*registries)` | **used-static** | name occurrences outside module: 7, tests: 0 |
| `expand_blocks_in_graph_dict` | `(graph_obj, blocks, *, max_depth)` | **used-static** | name occurrences outside module: 9, tests: 0 |
| `_find_block_nodes` | `()` | **used-internal** | name occurrences in module: 2 |
| `_map_inner_id` | `(iid)` | **used-internal** | name occurrences in module: 7 |

## `blockbus.memory`
**File:** `src/blockbus/memory.py`

### Classes

#### `MemoryBackend` — **used-static**

| method | signature | status | notes |
|---|---|---|---|
| `MemoryBackend.add` | `(self, scope, *, text, data, kind, meta)` | **used-static** | .name occurrences outside module: 18, tests: 4 |
| `MemoryBackend.search` | `(self, scope, query, k)` | **used-static** | .name occurrences outside module: 16, tests: 2 |
| `MemoryBackend.write` | `(self, scope, item)` | **used-static** | .name occurrences outside module: 4, tests: 2 |
| `MemoryBackend.search_top_k` | `(self, scope, query, top_k)` | **maybe-unused** | no .name usage found |

#### `SQLiteMemory` — **used-static**

SQLite memory with migrations and optional FTS5.

| method | signature | status | notes |
|---|---|---|---|
| `SQLiteMemory.__init__` | `(self, db_path)` | **special** |  |
| `SQLiteMemory.migrate` | `(self)` | **used-internal** | .name occurrences in module: 1 |
| `SQLiteMemory._migrate_to_v1` | `(self)` | **used-internal** | .name occurrences in module: 2 |
| `SQLiteMemory.add` | `(self, scope, *, text, data, kind, meta)` | **used-static** | .name occurrences outside module: 18, tests: 4 |
| `SQLiteMemory.search` | `(self, scope, query, k)` | **used-static** | .name occurrences outside module: 16, tests: 2 |

## `blockbus.message`
**File:** `src/blockbus/message.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_upgrade_structured_in_flat` | `(flat, schemas)` | **used-internal** | name occurrences in module: 3 |
| `_bb_default_meta` | `()` | **used-internal** | name occurrences in module: 3 |
| `_bb_message_text` | `(cls, text, **kwargs)` | **used-internal** | name occurrences in module: 2 |
| `_bb_message_structured` | `(cls, schema_uri, data, **kwargs)` | **used-internal** | name occurrences in module: 2 |

### Classes

#### `Sender` — **used-static**

#### `Recipient` — **used-static**

#### `Meta` — **used-static**

Transport metadata. Always present.

#### `Epistemic` — **used-static**

Epistemic status: what this message *is* (fact vs hypothesis etc.)

| method | signature | status | notes |
|---|---|---|---|
| `Epistemic.normalized_confidence` | `(self)` | **maybe-unused** | no .name usage found |

#### `Privacy` — **used-internal**

#### `Refs` — **used-static**

#### `Payload` — **used-static**

| method | signature | status | notes |
|---|---|---|---|
| `Payload._parse_structured` | `(cls, v)` | **used-framework** | decorators: field_validator, classmethod |
| `Payload.text_payload` | `(text)` | **used-static** | .name occurrences outside module: 4, tests: 1 |
| `Payload.structured_payload` | `(obj)` | **used-static** | .name occurrences outside module: 13, tests: 1 |

#### `Message` — **used-static**

Message M: the only object moving through the system.

| method | signature | status | notes |
|---|---|---|---|
| `Message.short` | `(self)` | **maybe-unused** | no .name usage found |
| `Message.core_dict` | `(self)` | **used-static** | .name occurrences outside module: 2, tests: 0 |
| `Message.ext_dict` | `(self)` | **used-static** | .name occurrences outside module: 2, tests: 0 |
| `Message.core_json` | `(self)` | **maybe-unused** | no .name usage found |
| `Message.ext_json` | `(self)` | **maybe-unused** | no .name usage found |
| `Message.to_wire` | `(self)` | **used-static** | .name occurrences outside module: 10, tests: 9 |
| `Message.from_wire` | `(obj, *, schemas)` | **used-static** | .name occurrences outside module: 12, tests: 7 |
| `Message.upgrade_structured` | `(self, schemas)` | **maybe-unused** | no .name usage found |

## `blockbus.ops`
**File:** `src/blockbus/ops/__init__.py`

Public API for declaring Circuit operators (plugins).

## `blockbus.ops.builtins`
**File:** `src/blockbus/ops/builtins.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `builtin_specs` | `()` | **used-internal** | name occurrences in module: 2 |
| `register_builtin_ops` | `(registry)` | **used-static** | name occurrences outside module: 2, tests: 0 |
| `register_builtin_specs` | `(registry)` | **used-static** | name occurrences outside module: 2, tests: 0 |

## `blockbus.ops.registry`
**File:** `src/blockbus/ops/registry.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `op` | `(name, *, spec, infer)` | **used-static** | name occurrences outside module: 338, tests: 49 |
| `_decorator` | `(fn)` | **used-internal** | name occurrences in module: 2 |

### Classes

#### `OpMeta` — **used-static**

| method | signature | status | notes |
|---|---|---|---|
| `OpMeta.dump_spec` | `(self)` | **maybe-unused** | no .name usage found |

#### `OperatorRegistry` — **used-static**

| method | signature | status | notes |
|---|---|---|---|
| `OperatorRegistry.__init__` | `(self)` | **special** |  |
| `OperatorRegistry.origin_context` | `(self, *, dist, group, ep_name)` | **used-static** | .name occurrences outside module: 3, tests: 0 |
| `OperatorRegistry._current_origin` | `(self)` | **used-static** | .name occurrences outside module: 4, tests: 0 |
| `OperatorRegistry.register` | `(self, name, fn, *, spec, infer, origin_dist, origin_group, origin_ep_name)` | **used-static** | .name occurrences outside module: 14, tests: 22 |
| `OperatorRegistry.register_meta` | `(self, meta)` | **used-static** | .name occurrences outside module: 6, tests: 0 |
| `OperatorRegistry.get` | `(self, name)` | **used-static** | .name occurrences outside module: 808, tests: 42 |
| `OperatorRegistry.get_meta` | `(self, name)` | **used-static** | .name occurrences outside module: 15, tests: 1 |
| `OperatorRegistry.list` | `(self)` | **used-static** | .name occurrences outside module: 16, tests: 0 |
| `OperatorRegistry.specs` | `(self)` | **used-static** | .name occurrences outside module: 3, tests: 0 |
| `OperatorRegistry.import_modules` | `(self, modules)` | **used-static** | .name occurrences outside module: 3, tests: 0 |
| `OperatorRegistry.load_entrypoints` | `(self, group, *, allow)` | **used-static** | .name occurrences outside module: 3, tests: 0 |

## `blockbus.ops.spec`
**File:** `src/blockbus/ops/spec.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_default_inputs_type` | `()` | **used-internal** | name occurrences in module: 3 |
| `_default_outputs_type` | `()` | **used-internal** | name occurrences in module: 3 |
| `infer_spec_from_callable` | `(name, fn)` | **used-static** | name occurrences outside module: 2, tests: 0 |

### Classes

#### `OpPort` — **used-static**

Message-level port contract (schema URIs + kinds).

This is used by gates (e.g., `type: port_contract`) to validate that a
message produced by an op can be accepted by the next op.

Notes
-----
- `kinds` refers to `Message.payload.kind` values.
- `schemas` refers to structured payload schema URIs (`tool.call/v1`, etc.).
- Empty lists mean "accept anything".

#### `OpSpec` — **used-static**

Portable operator contract.

- `inputs_schema` / `outputs_schema` are JSON Schema fragments.
- `strict` controls whether validation is strict (no coercion).
- `inferred` is True when auto-generated from type hints.

Ports v1
--------
`in_ports` / `out_ports` define optional message-level contracts
(kinds + schema URIs) usable by gates.

The runner may validate inputs/outputs if adapters are available.

#### `InferredAdapters` — **used-internal**

## `blockbus.packs`
**File:** `src/blockbus/packs/__init__.py`

Pack discovery & install helpers.

Packs are optional Python packages that expose BlockBus entrypoints:

- blockbus.ops
- blockbus.schemas
- blockbus.tools
- blockbus.ui

Optionally, a pack can also expose a manifest entrypoint:

- blockbus.pack

This module is intentionally small and best-effort.

## `blockbus.packs.discovery`
**File:** `src/blockbus/packs/discovery.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_iter_entrypoints` | `(group)` | **used-static** | name occurrences outside module: 2, tests: 0 |
| `discover_pack_manifests` | `()` | **used-static** | name occurrences outside module: 9, tests: 0 |
| `discover_pack_ids` | `()` | **used-static** | name occurrences outside module: 2, tests: 0 |
| `resolve_alias` | `(target, *, project_registry, manifests, builtin)` | **used-static** | name occurrences outside module: 2, tests: 0 |

## `blockbus.packs.identity`
**File:** `src/blockbus/packs/identity.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `build_pack_index` | `(*, include_groups)` | **used-static** | name occurrences outside module: 22, tests: 0 |
| `canonical_key` | `(token, index)` | **used-static** | name occurrences outside module: 14, tests: 3 |
| `dist_for_pack_id` | `(pack_id, index)` | **used-static** | name occurrences outside module: 2, tests: 0 |

### Classes

#### `PackIndexItem` — **used-static**

Aggregate view of a distribution providing BlockBus entrypoints.

| method | signature | status | notes |
|---|---|---|---|
| `PackIndexItem.primary_pack_id` | `(self)` | **used-static** | .name occurrences outside module: 9, tests: 0 |

## `blockbus.packs.install`
**File:** `src/blockbus/packs/install.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_is_pip_url_spec` | `(pip_spec)` | **used-internal** | name occurrences in module: 2 |
| `_is_pip_vcs_spec` | `(pip_spec)` | **used-internal** | name occurrences in module: 2 |
| `_guess_dist_name` | `(pip_spec)` | **used-internal** | name occurrences in module: 3 |
| `_read_lock` | `(path)` | **used-internal** | name occurrences in module: 2 |
| `_write_lock` | `(path, obj)` | **used-internal** | name occurrences in module: 2 |
| `pip_install` | `(spec, *, editable)` | **used-internal** | name occurrences in module: 2 |
| `install_pack` | `(project_root, target, *, editable, dry_run, yes)` | **used-static** | name occurrences outside module: 3, tests: 2 |

### Classes

#### `InstallResult` — **used-internal**

## `blockbus.packs.lock`
**File:** `src/blockbus/packs/lock.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `load_lock` | `(project_root)` | **used-static** | name occurrences outside module: 9, tests: 2 |
| `save_lock` | `(project_root, lock)` | **used-static** | name occurrences outside module: 3, tests: 2 |
| `normalize_lock` | `(project_root, *, index)` | **used-static** | name occurrences outside module: 2, tests: 3 |
| `freeze_lock` | `(project_root)` | **used-static** | name occurrences outside module: 2, tests: 0 |

## `blockbus.packs.manifest`
**File:** `src/blockbus/packs/manifest.py`

### Classes

#### `PackManifest` — **used-static**

| method | signature | status | notes |
|---|---|---|---|
| `PackManifest.__post_init__` | `(self)` | **special** |  |
| `PackManifest.from_obj` | `(obj)` | **used-static** | .name occurrences outside module: 1, tests: 0 |
| `PackManifest.to_obj` | `(self)` | **used-static** | .name occurrences outside module: 7, tests: 0 |

## `blockbus.packs.policy`
**File:** `src/blockbus/packs/policy.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `filter_allow_by_policy` | `(project_root, allow, *, plugins_cfg)` | **used-static** | name occurrences outside module: 2, tests: 0 |

### Classes

#### `CapabilityPolicy` — **used-internal**

| method | signature | status | notes |
|---|---|---|---|
| `CapabilityPolicy.from_plugins_config` | `(plugins_d)` | **used-internal** | .name occurrences in module: 1 |

## `blockbus.packs.policy_config`
**File:** `src/blockbus/packs/policy_config.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `load_plugins_policy` | `(project_root)` | **used-static** | name occurrences outside module: 4, tests: 0 |
| `_bool` | `(k, default)` | **used-internal** | name occurrences in module: 5 |
| `_list` | `(k)` | **used-internal** | name occurrences in module: 2 |
| `host_allowed` | `(host, allowed)` | **used-static** | name occurrences outside module: 2, tests: 0 |

### Classes

#### `PluginsPolicy` — **used-internal**

## `blockbus.packs.provenance`
**File:** `src/blockbus/packs/provenance.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_canon_dist` | `(dist)` | **used-internal** | name occurrences in module: 2 |
| `build_provenance_index` | `(project)` | **used-static** | name occurrences outside module: 4, tests: 0 |
| `_bucket` | `(dist)` | **used-internal** | name occurrences in module: 5 |

### Classes

#### `OriginRef` — **used-static**

Origin of a registered item.

- dist: canonical distribution name when known (preferred identity token)
- group: entrypoint group (e.g. "blockbus.ops") or "builtin" / "local"
- ep_name: entrypoint name within the group (best-effort)

All fields are strings; empty string means "unknown/unavailable".

| method | signature | status | notes |
|---|---|---|---|
| `OriginRef.to_obj` | `(self)` | **used-static** | .name occurrences outside module: 7, tests: 0 |

## `blockbus.packs.registry`
**File:** `src/blockbus/packs/registry.py`

Built-in alias registry (best-effort).

This is intentionally small. In real deployments, users can install packs by
package name or editable path.

Aliases exist to support commands like:

  blockbus install webtools

## `blockbus.packs.registry_local`
**File:** `src/blockbus/packs/registry_local.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `load_registry` | `(project_root)` | **used-static** | name occurrences outside module: 2, tests: 0 |
| `load_effective_registry` | `(project_root)` | **used-static** | name occurrences outside module: 2, tests: 0 |
| `save_registry` | `(project_root, aliases)` | **used-internal** | name occurrences in module: 3 |
| `set_alias` | `(project_root, alias, spec)` | **used-static** | name occurrences outside module: 2, tests: 0 |
| `remove_alias` | `(project_root, alias)` | **used-static** | name occurrences outside module: 2, tests: 0 |

## `blockbus.packs.sources`
**File:** `src/blockbus/packs/sources.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_read_json` | `(path)` | **used-static** | name occurrences outside module: 6, tests: 0 |
| `load_sources` | `(project_root)` | **used-static** | name occurrences outside module: 4, tests: 0 |
| `save_sources` | `(project_root, sources)` | **used-internal** | name occurrences in module: 3 |
| `add_source` | `(project_root, source_id, uri, *, priority, ttl_seconds)` | **used-static** | name occurrences outside module: 2, tests: 0 |
| `remove_source` | `(project_root, source_id)` | **used-static** | name occurrences outside module: 2, tests: 0 |
| `_cache_path` | `(project_root, source_id)` | **used-internal** | name occurrences in module: 2 |
| `_is_url` | `(uri)` | **used-internal** | name occurrences in module: 2 |
| `refresh_source` | `(project_root, src, *, force, timeout_seconds)` | **used-static** | name occurrences outside module: 2, tests: 3 |
| `load_source_registry` | `(project_root, src)` | **used-internal** | name occurrences in module: 2 |
| `load_combined_registry` | `(project_root)` | **used-static** | name occurrences outside module: 2, tests: 0 |

### Classes

#### `RegistrySource` — **used-static**

## `blockbus.packs.verify`
**File:** `src/blockbus/packs/verify.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `verify_packs` | `(project_root, *, allow)` | **used-static** | name occurrences outside module: 2, tests: 0 |

### Classes

#### `VerifyResult` — **used-internal**

## `blockbus.ports`
**File:** `src/blockbus/ports.py`

### Classes

#### `PortSpec` — **used-static**

Declaration of what a port can receive / emit.

| method | signature | status | notes |
|---|---|---|---|
| `PortSpec.accepts` | `(self, m)` | **used-internal** | .name occurrences in module: 1 |

#### `Port` — **maybe-unused**

| method | signature | status | notes |
|---|---|---|---|
| `Port.accepts` | `(self, m)` | **used-internal** | .name occurrences in module: 1 |

## `blockbus.project`
**File:** `src/blockbus/project.py`

### Classes

#### `LLMProfile` — **used-static**

A named LLM configuration.

Profiles exist so a single project can use multiple models/endpoints
(e.g. a cheap router + a strong writer + a local tool-caller).

The runtime must remain usable when no profile system is configured.

#### `MemoryConfig` — **used-static**

#### `ToolProfile` — **used-internal**

Project-level tool profile.

A profile provides a stable name that maps to:
- a tool name (ToolHub)
- a state/config dict merged into args (defaults < node args)

Profiles are stored in blockbus.toml under [tools.profiles.<name>].

#### `Project` — **used-static**

| method | signature | status | notes |
|---|---|---|---|
| `Project.__init__` | `(self, root, llm_cfg, mem_cfg, *, llm_profiles, llm_default_profile, plugin_allow)` | **special** |  |
| `Project.ui` | `(self)` | **used-static** | .name occurrences outside module: 16, tests: 1 |
| `Project.init` | `(root, *, provider, model, base_url)` | **used-static** | .name occurrences outside module: 2, tests: 17 |
| `Project.load` | `(root)` | **used-static** | .name occurrences outside module: 38, tests: 6 |
| `Project._load_system_text` | `(d)` | **maybe-unused** | no .name usage found |
| `Project.get_llm` | `(self, profile)` | **used-static** | .name occurrences outside module: 7, tests: 1 |
| `Project._make_llm_from_cfg` | `(self, cfg)` | **used-internal** | .name occurrences in module: 1 |
| `Project._make_memory` | `(self)` | **used-internal** | .name occurrences in module: 1 |

## `blockbus.repair`
**File:** `src/blockbus/repair/__init__.py`

Repair engine (gate adaptation).

This package is optional and lightweight.

Gates in BlockBus can run in a *blocking* mode (classic contracts) or in an
*adaptive* mode where the system attempts to repair/coerce a message to match
the expected port contract.

## `blockbus.repair.engine`
**File:** `src/blockbus/repair/engine.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_utc_iso` | `()` | **used-static** | name occurrences outside module: 11, tests: 0 |
| `_get_schema_registry` | `(ctx)` | **used-internal** | name occurrences in module: 2 |
| `_message_brief` | `(m, *, max_chars)` | **used-internal** | name occurrences in module: 2 |

### Classes

#### `RepairResult` — **used-static**

#### `RepairEngine` — **used-static**

A small message repair engine.

| method | signature | status | notes |
|---|---|---|---|
| `RepairEngine.__init__` | `(self, *, enable_llm)` | **special** |  |
| `RepairEngine.repair` | `(self, m, *, expected_kinds, expected_schemas, mode, ctx, state, llm_profile)` | **used-static** | .name occurrences outside module: 9, tests: 2 |
| `RepairEngine._candidate_dict` | `(self, m)` | **used-internal** | .name occurrences in module: 2 |
| `RepairEngine._deterministic_text_to_dict` | `(self, m)` | **used-internal** | .name occurrences in module: 2 |
| `RepairEngine._build_structured` | `(self, src, schema, data, schemas_reg, *, require_known)` | **used-internal** | .name occurrences in module: 3 |
| `RepairEngine._llm_repair_to_schema` | `(self, llm, m, *, schema, state, max_chars)` | **used-internal** | .name occurrences in module: 1 |

## `blockbus.runtime`
**File:** `src/blockbus/runtime/__init__.py`

Runtime helpers (Regime 2).

## `blockbus.runtime.artifacts`
**File:** `src/blockbus/runtime/artifacts.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_ensure_parent` | `(p)` | **used-internal** | name occurrences in module: 5 |
| `write_graph_json` | `(graph, path)` | **used-static** | name occurrences outside module: 7, tests: 0 |
| `write_ui_json` | `(ui_registry, path)` | **used-static** | name occurrences outside module: 4, tests: 0 |
| `write_state_json` | `(state, path)` | **used-static** | name occurrences outside module: 7, tests: 0 |
| `make_run_dir` | `(project_root, run_id)` | **used-static** | name occurrences outside module: 7, tests: 0 |
| `default_run_id` | `()` | **used-static** | name occurrences outside module: 7, tests: 0 |

### Classes

#### `NdjsonEventSink` — **used-static**

Callable sink that writes one JSON object per line.

| method | signature | status | notes |
|---|---|---|---|
| `NdjsonEventSink.__enter__` | `(self)` | **special** |  |
| `NdjsonEventSink.__exit__` | `(self, exc_type, exc, tb)` | **special** |  |
| `NdjsonEventSink.__call__` | `(self, event)` | **special** |  |

## `blockbus.runtime.compiler`
**File:** `src/blockbus/runtime/compiler.py`

### Classes

#### `ActCompiler` — **maybe-unused**

Produces candidate cognitive acts (ACT) from an incoming message.

| method | signature | status | notes |
|---|---|---|---|
| `ActCompiler.compile` | `(self, scene, incoming)` | **used-static** | .name occurrences outside module: 9, tests: 4 |

#### `HeuristicCompiler` — **used-static**

A no-LLM compiler: useful for tests and bootstrapping.

Rules:
- If message is a question (ends with '?'), propose `ASK_CLARIFICATION`.
- Else propose `RENDER_ANSWER` with the text echoed back.

| method | signature | status | notes |
|---|---|---|---|
| `HeuristicCompiler.compile` | `(self, scene, incoming)` | **used-static** | .name occurrences outside module: 9, tests: 4 |

## `blockbus.runtime.compiler_llm`
**File:** `src/blockbus/runtime/compiler_llm.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_compiler_prompt` | `(user_text, strict, max_acts, context)` | **used-internal** | name occurrences in module: 2 |
| `_parse_acts_json` | `(text)` | **used-internal** | name occurrences in module: 2 |

### Classes

#### `LLMJsonCompiler` — **used-static**

Compile ACT candidates by asking an LLM to emit JSON.

This is deliberately strict about format, but used through soft-fail:
if JSON parsing fails, you can fall back to a heuristic compiler.

| method | signature | status | notes |
|---|---|---|---|
| `LLMJsonCompiler.compile` | `(self, scene, incoming)` | **used-static** | .name occurrences outside module: 9, tests: 4 |

## `blockbus.runtime.executor`
**File:** `src/blockbus/runtime/executor.py`

### Classes

#### `ActExecutor` — **used-static**

| method | signature | status | notes |
|---|---|---|---|
| `ActExecutor.execute` | `(self, scene, acts)` | **used-static** | .name occurrences outside module: 19, tests: 0 |
| `ActExecutor._run_tool` | `(self, scene, act, tool_name)` | **used-internal** | .name occurrences in module: 1 |
| `ActExecutor._write_memory` | `(self, scene, act, scope)` | **used-internal** | .name occurrences in module: 1 |

## `blockbus.runtime.memory`
**File:** `src/blockbus/runtime/memory.py`

### Classes

#### `MemoryBackend` — **used-static**

Minimal protocol used by the PVM-lite executor.

| method | signature | status | notes |
|---|---|---|---|
| `MemoryBackend.write` | `(self, scope, item)` | **used-static** | .name occurrences outside module: 4, tests: 2 |
| `MemoryBackend.search` | `(self, scope, query, top_k)` | **used-static** | .name occurrences outside module: 16, tests: 2 |

#### `InMemoryBackend` — **used-static**

| method | signature | status | notes |
|---|---|---|---|
| `InMemoryBackend.write` | `(self, scope, item)` | **used-static** | .name occurrences outside module: 4, tests: 2 |
| `InMemoryBackend.search` | `(self, scope, query, top_k)` | **used-static** | .name occurrences outside module: 16, tests: 2 |

#### `SQLiteBackend` — **used-internal**

Adapter around the high-level SQLiteMemory.

| method | signature | status | notes |
|---|---|---|---|
| `SQLiteBackend.open` | `(cls, path)` | **used-static** | .name occurrences outside module: 3, tests: 0 |
| `SQLiteBackend.write` | `(self, scope, item)` | **used-static** | .name occurrences outside module: 4, tests: 2 |
| `SQLiteBackend.search` | `(self, scope, query, top_k)` | **used-static** | .name occurrences outside module: 16, tests: 2 |

## `blockbus.runtime.renderer`
**File:** `src/blockbus/runtime/renderer.py`

### Classes

#### `TraceRenderer` — **used-static**

Render a user-facing message from committed trace items.

Invariant I4: output must be trace-derived. This renderer only looks at the trace.

| method | signature | status | notes |
|---|---|---|---|
| `TraceRenderer.render` | `(self, scene)` | **used-static** | .name occurrences outside module: 3, tests: 0 |

## `blockbus.runtime.run`
**File:** `src/blockbus/runtime/run.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `run_graph` | `(project, graph, *, input_text, state, env, start, max_steps, event_sink, edge_strategy, emit_legacy_edge_fire)` | **used-static** | name occurrences outside module: 10, tests: 2 |
| `run_graph_async` | `(project, graph, *, input_text, state, env, start, max_steps, event_sink, edge_strategy, emit_legacy_edge_fire)` | **used-static** | name occurrences outside module: 6, tests: 0 |

## `blockbus.runtime.runner`
**File:** `src/blockbus/runtime/runner.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_act_message` | `(scene, act)` | **maybe-unused** | no name usage found |
| `_decision_message` | `(scene, act, reasons, flags)` | **maybe-unused** | no name usage found |

### Classes

#### `Runner` — **used-static**

PVM-lite runtime: propose -> verify -> commit -> execute -> render.

| method | signature | status | notes |
|---|---|---|---|
| `Runner.__post_init__` | `(self)` | **special** |  |
| `Runner.run_scene` | `(self, scene, incoming)` | **used-static** | .name occurrences outside module: 0, tests: 1 |

## `blockbus.runtime.scene`
**File:** `src/blockbus/runtime/scene.py`

### Classes

#### `PolicyState` — **used-internal**

#### `Budgets` — **used-internal**

#### `ModulationBus` — **used-internal**

Small global modulation vector (neuromodulator metaphor, not biology).

| method | signature | status | notes |
|---|---|---|---|
| `ModulationBus.apply_delta` | `(self, delta)` | **used-static** | .name occurrences outside module: 1, tests: 0 |

#### `SceneState` — **used-internal**

#### `Scene` — **used-static**

Execution context (PVM-lite 'Scene').

| method | signature | status | notes |
|---|---|---|---|
| `Scene.append` | `(self, *messages)` | **used-static** | .name occurrences outside module: 224, tests: 13 |
| `Scene.has_consent` | `(self, scope, token)` | **used-static** | .name occurrences outside module: 2, tests: 0 |

## `blockbus.runtime.verifiers`
**File:** `src/blockbus/runtime/verifiers.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_is_effect_known` | `(effect)` | **used-internal** | name occurrences in module: 2 |

### Classes

#### `VerificationResult` — **used-internal**

#### `ActVerifier` — **used-static**

PVM-lite verifier. Enforces invariants without being 'security-only'.

| method | signature | status | notes |
|---|---|---|---|
| `ActVerifier.verify` | `(self, scene, act)` | **used-static** | .name occurrences outside module: 3, tests: 0 |

## `blockbus.scaffold`
**File:** `src/blockbus/scaffold.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `normalize_pkg` | `(name)` | **used-internal** | name occurrences in module: 2 |
| `craft_plugin` | `(*, name, out_dir, ops, with_schemas, with_tools, with_ui)` | **used-static** | name occurrences outside module: 10, tests: 0 |
| `craft_local_ops` | `(*, project_root, module, ops)` | **used-static** | name occurrences outside module: 4, tests: 0 |

### Classes

#### `CraftResult` — **used-internal**

## `blockbus.schemas`
**File:** `src/blockbus/schemas/__init__.py`

Structured payload schemas for BlockBus.

- `core` contains the canonical Message M schemas shipped by the stable core.
- `cog` contains *optional* cognitive/ToM reference schemas (not auto-registered).

## `blockbus.schemas.cog`
**File:** `src/blockbus/schemas/cog.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `register_cog_schemas` | `(registry)` | **used-internal** | name occurrences in module: 3 |

### Classes

#### `TomProfileV1` — **used-internal**

#### `ReflexiveNoteV1` — **used-internal**

## `blockbus.schemas.core`
**File:** `src/blockbus/schemas/core.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `make_structured` | `(schema_uri, data)` | **maybe-unused** | no name usage found |
| `make_structured_any` | `(schema_uri, data)` | **used-static** | name occurrences outside module: 5, tests: 0 |

### Classes

#### `StructuredBase` — **used-static**

Base class for structured payloads.

JSON field name is `schema`, but in Python we use `schema_uri` to avoid clashing
with Pydantic internals.

#### `StructuredUnknown` — **used-static**

Fallback for non-core / extension schemas.

Rationale
---------
BlockBus is designed to be permanently graftable. The stable core must not
hard-fail when it sees a schema it doesn't know about.

- Core schemas are validated strictly (extra=forbid).
- Unknown schemas are preserved (extra=allow) so they can round-trip.

#### `LlmPromptRequestV1` — **used-static**

#### `LlmOutputV1` — **used-static**

#### `ToolCallV1` — **used-static**

#### `ToolResultV1` — **used-static**

#### `PolicyDecisionV1` — **used-static**

#### `ClaimsPackV1` — **used-static**

#### `ModulationDeltaV1` — **used-static**

#### `MemoryOpV1` — **used-static**

#### `ControlSignalV1` — **used-static**

#### `ErrorReportV1` — **used-static**

#### `DataTextV1` — **used-static**

A simple, UI-friendly text view.

Notes
-----
This schema is intentionally small and stable. It acts as a projection
target for transducers and sinks (output.text).

#### `DataJsonV1` — **used-static**

A simple, UI-friendly JSON view.

`value` must be JSON-serializable (dict/list/str/number/bool/null).

We keep `ok`/`error` optional for backward compatibility with
`transduce.parse_json` which records parse success/failure.

#### `ObsV1` — **used-static**

#### `EvidV1` — **used-static**

#### `ActProofV1` — **used-internal**

#### `ActV1` — **used-static**

#### `DecisionV1` — **used-static**

#### `MetricV1` — **used-static**

#### `PerspectiveV1` — **used-static**

## `blockbus.secrets`
**File:** `src/blockbus/secrets.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_store_pref` | `()` | **used-internal** | name occurrences in module: 2 |
| `_try_keyring_set` | `(key, value)` | **used-internal** | name occurrences in module: 2 |
| `_try_keyring_get` | `(key)` | **maybe-unused** | no name usage found |
| `_envfile_path` | `(project_root)` | **used-internal** | name occurrences in module: 3 |
| `_read_envfile` | `(path)` | **used-internal** | name occurrences in module: 3 |
| `_write_envfile` | `(path, data)` | **used-internal** | name occurrences in module: 2 |
| `_vault_path` | `(project_root)` | **used-internal** | name occurrences in module: 3 |
| `_vault_available` | `()` | **used-internal** | name occurrences in module: 3 |
| `_vault_get_passphrase` | `()` | **used-internal** | name occurrences in module: 3 |
| `_vault_derive_key` | `(passphrase, salt)` | **used-internal** | name occurrences in module: 3 |
| `_vault_load_all` | `(path)` | **used-internal** | name occurrences in module: 3 |
| `_vault_save_all` | `(path, data)` | **used-internal** | name occurrences in module: 2 |
| `set_secret` | `(project_root, key, value)` | **used-static** | name occurrences outside module: 2, tests: 0 |
| `load_secrets` | `(project_root)` | **used-static** | name occurrences outside module: 18, tests: 0 |

## `blockbus.stack`
**File:** `src/blockbus/stack.py`

### Classes

#### `Stack` — **used-static**

Python-side composition API (mirrors Circuit DSL).

| method | signature | status | notes |
|---|---|---|---|
| `Stack.__init__` | `(self, *, llm, memory, tools)` | **special** |  |
| `Stack.then` | `(self, block)` | **maybe-unused** | no .name usage found |
| `Stack.run` | `(self, ctx, *, input_text, env)` | **used-static** | .name occurrences outside module: 11, tests: 2 |
| `Stack.run_text` | `(self, input_text, *, ctx)` | **maybe-unused** | no .name usage found |

#### `Stack._Ctx` — **used-internal**

| method | signature | status | notes |
|---|---|---|---|
| `Stack.__init__` | `(self, *, llm, memory, tools)` | **special** |  |
| `Stack.then` | `(self, block)` | **maybe-unused** | no .name usage found |
| `Stack.run` | `(self, ctx, *, input_text, env)` | **used-static** | .name occurrences outside module: 11, tests: 2 |
| `Stack.run_text` | `(self, input_text, *, ctx)` | **maybe-unused** | no .name usage found |

## `blockbus.tools`
**File:** `src/blockbus/tools.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_accepts_kwargs` | `(fn)` | **used-internal** | name occurrences in module: 2 |

### Classes

#### `ToolProvider` — **used-static**

Optional plugin interface.

A provider can expose many tools (e.g. a LangChain toolset), and must be
callable by name.

| method | signature | status | notes |
|---|---|---|---|
| `ToolProvider.list_tools` | `(self)` | **used-internal** | .name occurrences in module: 3 |
| `ToolProvider.call_tool` | `(self, tool_name, args)` | **used-internal** | .name occurrences in module: 1 |
| `ToolProvider.list_tool_specs` | `(self)` | **maybe-unused** | no .name usage found |
| `ToolProvider.get_tool_spec` | `(self, tool_name)` | **maybe-unused** | no .name usage found |

#### `ToolInfo` — **used-internal**

#### `ToolHub` — **used-static**

Dispatch to local functions and optional providers.

| method | signature | status | notes |
|---|---|---|---|
| `ToolHub.__init__` | `(self)` | **special** |  |
| `ToolHub.origin_context` | `(self, *, dist, group, ep_name)` | **used-static** | .name occurrences outside module: 3, tests: 0 |
| `ToolHub._current_origin` | `(self)` | **used-static** | .name occurrences outside module: 4, tests: 0 |
| `ToolHub._provider_origin` | `(self, provider)` | **used-internal** | .name occurrences in module: 2 |
| `ToolHub.register` | `(self, name, fn, *, spec, origin_dist, origin_group, origin_ep_name)` | **used-static** | .name occurrences outside module: 16, tests: 22 |
| `ToolHub.get_spec` | `(self, name)` | **used-static** | .name occurrences outside module: 3, tests: 0 |
| `ToolHub.add_provider` | `(self, provider, *, origin)` | **used-static** | .name occurrences outside module: 0, tests: 2 |
| `ToolHub.load_entrypoints` | `(self, *, allow)` | **used-static** | .name occurrences outside module: 3, tests: 0 |
| `ToolHub.origin_for` | `(self, tool_name)` | **used-static** | .name occurrences outside module: 6, tests: 0 |
| `ToolHub.list` | `(self, *, include_providers)` | **used-static** | .name occurrences outside module: 16, tests: 0 |
| `ToolHub.list_specs` | `(self)` | **used-static** | .name occurrences outside module: 1, tests: 0 |
| `ToolHub.call` | `(self, name, args)` | **used-static** | .name occurrences outside module: 42, tests: 7 |

## `blockbus.toolspec`
**File:** `src/blockbus/toolspec.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_signature_str` | `(fn)` | **used-internal** | name occurrences in module: 2 |
| `_infer_json_schema_for_params` | `(fn, *, include)` | **used-internal** | name occurrences in module: 3 |
| `tool` | `(name, *, summary, classes, state)` | **used-static** | name occurrences outside module: 100, tests: 5 |
| `deco` | `(fn)` | **used-internal** | name occurrences in module: 6 |
| `input_` | `(name, *, py, schema)` | **used-internal** | name occurrences in module: 2 |
| `deco` | `(fn)` | **used-internal** | name occurrences in module: 6 |
| `output` | `(name, *, schema, kinds, json_string, summary)` | **used-static** | name occurrences outside module: 137, tests: 48 |
| `deco` | `(fn)` | **used-internal** | name occurrences in module: 6 |

### Classes

#### `ToolMeta` — **used-internal**

#### `_GlobalTools` — **used-internal**

| method | signature | status | notes |
|---|---|---|---|
| `_GlobalTools.__init__` | `(self)` | **special** |  |
| `_GlobalTools.register` | `(self, meta)` | **used-static** | .name occurrences outside module: 15, tests: 22 |
| `_GlobalTools.list` | `(self)` | **used-static** | .name occurrences outside module: 16, tests: 0 |

## `blockbus.ui`
**File:** `src/blockbus/ui/__init__.py`

## `blockbus.ui.builtin`
**File:** `src/blockbus/ui/builtin.py`

## `blockbus.ui.catalog_defaults`
**File:** `src/blockbus/ui/catalog_defaults.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `project_defaults` | `(project)` | **used-static** | name occurrences outside module: 10, tests: 2 |

## `blockbus.ui.dev_api`
**File:** `src/blockbus/ui/dev_api.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_json_response` | `(handler, code, obj, *, cors_origin)` | **used-static** | name occurrences outside module: 30, tests: 0 |
| `_read_json` | `(handler)` | **used-static** | name occurrences outside module: 7, tests: 0 |
| `serve_dev_api` | `(*, host, port, project_path, allow_run, allow_write_artifacts, cors_origin, require_header)` | **used-static** | name occurrences outside module: 2, tests: 0 |

### Classes

#### `DevApiConfig` — **used-static**

#### `Handler` — **used-static**

| method | signature | status | notes |
|---|---|---|---|
| `Handler.log_message` | `(self, format, *args)` | **maybe-unused** | no .name usage found |
| `Handler.do_OPTIONS` | `(self)` | **maybe-unused** | no .name usage found |
| `Handler.do_GET` | `(self)` | **maybe-unused** | no .name usage found |
| `Handler.do_POST` | `(self)` | **maybe-unused** | no .name usage found |
| `Handler.sink` | `(ev)` | **maybe-unused** | no .name usage found |

## `blockbus.ui.hints`
**File:** `src/blockbus/ui/hints.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `build_ui_hints` | `(project_defaults)` | **used-static** | name occurrences outside module: 4, tests: 0 |

## `blockbus.ui.npm_doctor`
**File:** `src/blockbus/ui/npm_doctor.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_looks_internal` | `(text)` | **used-internal** | name occurrences in module: 4 |
| `candidate_npmrc_files` | `(project_root)` | **used-static** | name occurrences outside module: 2, tests: 0 |
| `uninstall_internal_registry` | `(paths, *, apply, set_registry_npmjs, backup)` | **used-static** | name occurrences outside module: 2, tests: 0 |

### Classes

#### `NpmrcEdit` — **used-internal**

## `blockbus.ui.registry`
**File:** `src/blockbus/ui/registry.py`

### Classes

#### `UIProviderError` — **used-static**

#### `UIRegistry` — **used-static**

| method | signature | status | notes |
|---|---|---|---|
| `UIRegistry.__init__` | `(self)` | **special** |  |
| `UIRegistry.origin_context` | `(self, *, dist, group, ep_name)` | **used-static** | .name occurrences outside module: 3, tests: 0 |
| `UIRegistry._current_origin` | `(self)` | **used-static** | .name occurrences outside module: 5, tests: 0 |
| `UIRegistry.register` | `(self, meta, *, origin_dist, origin_group, origin_ep_name)` | **used-static** | .name occurrences outside module: 12, tests: 22 |
| `UIRegistry.origin_for` | `(self, op)` | **used-static** | .name occurrences outside module: 6, tests: 0 |
| `UIRegistry.get` | `(self, op)` | **used-static** | .name occurrences outside module: 808, tests: 42 |
| `UIRegistry.list` | `(self)` | **used-static** | .name occurrences outside module: 16, tests: 0 |
| `UIRegistry.ensure_loaded` | `(self, *, allow)` | **used-static** | .name occurrences outside module: 5, tests: 0 |
| `UIRegistry._load_entrypoints` | `(self, group, *, allow)` | **used-internal** | .name occurrences in module: 1 |

## `blockbus.ui.serve`
**File:** `src/blockbus/ui/serve.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_guess_dist_dir` | `(project_root)` | **used-internal** | name occurrences in module: 2 |
| `_static_response` | `(handler, code, data, *, content_type)` | **used-internal** | name occurrences in module: 4 |
| `_read_file_safe` | `(dist_dir, rel)` | **used-internal** | name occurrences in module: 2 |
| `serve_ui` | `(*, host, port, project_path, dist_dir, allow_run, allow_write_artifacts, cors_origin, require_header)` | **used-static** | name occurrences outside module: 4, tests: 0 |

### Classes

#### `UiServeConfig` — **used-internal**

#### `Handler` — **used-static**

| method | signature | status | notes |
|---|---|---|---|
| `Handler.log_message` | `(self, format, *args)` | **maybe-unused** | no .name usage found |
| `Handler.do_OPTIONS` | `(self)` | **maybe-unused** | no .name usage found |
| `Handler.do_GET` | `(self)` | **maybe-unused** | no .name usage found |
| `Handler.do_POST` | `(self)` | **maybe-unused** | no .name usage found |
| `Handler.sink` | `(ev)` | **maybe-unused** | no .name usage found |

## `blockbus.ui.spec`
**File:** `src/blockbus/ui/spec.py`

### Classes

#### `BlockUIMeta` — **used-static**

## `blockbus.utils`
**File:** `src/blockbus/utils.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `entrypoint_dist_name` | `(ep)` | **used-static** | name occurrences outside module: 13, tests: 0 |
| `entrypoint_is_allowed` | `(ep, allow)` | **used-static** | name occurrences outside module: 12, tests: 0 |
| `now_iso` | `()` | **used-static** | name occurrences outside module: 6, tests: 0 |
| `new_id` | `()` | **used-static** | name occurrences outside module: 17, tests: 0 |
| `deep_copy` | `(x)` | **used-static** | name occurrences outside module: 15, tests: 0 |
| `_copy` | `(v)` | **used-internal** | name occurrences in module: 7 |
| `dotted_get` | `(d, path, default)` | **used-static** | name occurrences outside module: 44, tests: 12 |
| `dotted_set` | `(d, path, value)` | **used-static** | name occurrences outside module: 58, tests: 0 |
| `ensure_list` | `(x)` | **used-static** | name occurrences outside module: 2, tests: 0 |
| `clamp01` | `(x)` | **used-static** | name occurrences outside module: 2, tests: 0 |

## `blockbus.vectorstore`
**File:** `src/blockbus/vectorstore.py`

### Functions

| name | signature | status | notes |
|---|---|---|---|
| `_cosine` | `(a, b)` | **used-internal** | name occurrences in module: 2 |
| `load_embedding_entrypoints` | `(group)` | **used-static** | name occurrences outside module: 2, tests: 0 |
| `load_vectorstore_entrypoints` | `(group)` | **used-static** | name occurrences outside module: 2, tests: 0 |

### Classes

#### `EmbeddingModel` — **used-internal**

Embed text to a fixed-size vector (list[float]).

| method | signature | status | notes |
|---|---|---|---|
| `EmbeddingModel.embed` | `(self, text)` | **used-static** | .name occurrences outside module: 3, tests: 0 |

#### `HashEmbeddingModel` — **used-static**

A deterministic local embedding (hashed bag-of-bytes).

This is not 'semantic' in the modern sense, but it's stable, cheap,
and dependency-free — good for plumbing, tests, and MVP.

| method | signature | status | notes |
|---|---|---|---|
| `HashEmbeddingModel.embed` | `(self, text)` | **used-static** | .name occurrences outside module: 3, tests: 0 |

#### `VectorStore` — **used-internal**

Store and search vectors by scope.

| method | signature | status | notes |
|---|---|---|---|
| `VectorStore.add` | `(self, scope, *, text, vector, meta)` | **used-static** | .name occurrences outside module: 19, tests: 4 |
| `VectorStore.search` | `(self, scope, *, vector, k)` | **used-static** | .name occurrences outside module: 17, tests: 2 |

#### `SQLiteVectorStore` — **used-static**

Tiny sqlite vector store.

Stores vectors as JSON arrays. Search is Python-side, so it is not meant
for huge datasets — but it is very reliable for MVP and community plugins.

| method | signature | status | notes |
|---|---|---|---|
| `SQLiteVectorStore.__init__` | `(self, db_path)` | **special** |  |
| `SQLiteVectorStore._migrate` | `(self)` | **used-internal** | .name occurrences in module: 1 |
| `SQLiteVectorStore.add` | `(self, scope, *, text, vector, meta)` | **used-static** | .name occurrences outside module: 19, tests: 4 |
| `SQLiteVectorStore.search` | `(self, scope, *, vector, k)` | **used-static** | .name occurrences outside module: 17, tests: 2 |

