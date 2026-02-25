from __future__ import annotations

"""Built-in UI hints for core ops.

These hints are **non-normative**. The runtime never depends on them.
They exist so a lightweight UI can present a decent default palette
without requiring any project-specific UI plugin.

Design goal: keep this file tiny and stable.
"""

from .spec import BlockUIMeta


BUILTIN_UI = [
    # Core / plumbing
    BlockUIMeta(op="input.normalize", label="Normalize input", category="Core"),
    BlockUIMeta(op="input.user_text", label="User text", category="Core"),
    BlockUIMeta(op="output.text", label="Output text", category="Core"),
    BlockUIMeta(op="output.json", label="Output JSON", category="Core"),
    BlockUIMeta(op="block.use", label="Block (macro)", category="Blocks"),

    # Guards
    BlockUIMeta(op="guards.json_parse", label="Parse JSON", category="Guards"),

    # Debug
    BlockUIMeta(op="debug.tap", label="Tap (debug)", category="Debug"),

    # LLM
    BlockUIMeta(op="llm.prompt", label="LLM Prompt", category="LLM", reset_keys=["profile","temperature","max_tokens","json_mode"]),
    BlockUIMeta(op="llm.chat", label="LLM Chat", category="LLM", reset_keys=["profile","system","temperature","max_tokens","json_mode"]),

    # Tools
    BlockUIMeta(op="tools.call", label="Call tool", category="Tools"),
    BlockUIMeta(op="tools.batch", label="Tools batch", category="Tools"),

    # Transducers
    BlockUIMeta(op="transduce.to_text", label="To text (transducer)", category="Transducers"),
    BlockUIMeta(op="transduce.parse_json", label="Parse JSON (transducer)", category="Transducers"),
    BlockUIMeta(op="transduce.extract", label="Extract (transducer)", category="Transducers"),

    # Memory
    BlockUIMeta(op="memory.search", label="Memory search", category="Memory"),
    BlockUIMeta(op="memory.add", label="Memory add", category="Memory"),
    BlockUIMeta(op="memory.embed_add", label="Memory embed add", category="Memory"),
    BlockUIMeta(op="memory.embed_search", label="Memory embed search", category="Memory"),
    BlockUIMeta(op="memory.hybrid_search", label="Memory hybrid search", category="Memory"),

    # Prompt/files
    BlockUIMeta(op="prompt.load", label="Prompt load", category="Prompt/files"),
    BlockUIMeta(op="prompt.save", label="Prompt save", category="Prompt/files"),
    BlockUIMeta(op="prompt.compose", label="Prompt compose", category="Prompt/files"),
    BlockUIMeta(op="prompt.edit", label="Prompt edit", category="Prompt/files"),
]
