from __future__ import annotations

"""UI Macro Blocks (subgraphs) - expanded to pure ops before execution.

Philosophy
----------
- A "block" is **not** a composite runtime op.
- It is a *stored subgraph template* that the UI can reuse.
- Before execution, block.use nodes are expanded into their underlying ops.

This keeps the runtime auditable: the real run graph is always a graph of
atomic ops.

Wire format
-----------
Blocks are carried as plain dicts (JSON-serializable) in one of two ways:

1) UI payload (preferred for /api/dev/run):
   payload.blocks = {"MyBlock": { ...block_def... }, ...}

2) Project files (for CLI runs):
   - <project>/.blockbus/blocks.json
   - <project>/blocks.json
   - <project>/blocks/*.json (one block per file)

A block_def shape:
{
  "version": 1,
  "name": "MyBlock",
  "graph": {"version":1,"entry":"...","nodes":[...],"edges":[...]},
  "layout": { ... optional ui layout ... },
  "io": {
    "inputs": [{"name":"inA","node":"n1","port":"in"}, ...],
    "outputs": [{"name":"outA","node":"n9","port":"out"}, ...]
  }
}

Expansion rules
--------------
- The block.use node is removed.
- Inner node ids are prefixed with '<blockNodeId>__'.
- External edges that hit the block node are rewired to the mapped inner ports.

This module is intentionally small and best-effort.
"""

from pathlib import Path
from typing import Any, Dict, Optional

from .utils import deep_copy


def load_blocks_from_project_root(root: Path) -> Dict[str, dict]:
    """Load blocks from a project directory (best-effort)."""
    out: Dict[str, dict] = {}

    def _load_json(path: Path) -> Optional[dict]:
        try:
            if not path.exists() or not path.is_file():
                return None
            import json
            return json.loads(path.read_text(encoding='utf-8'))
        except Exception:
            return None

    # Registry file(s)
    for cand in [root / '.blockbus' / 'blocks.json', root / 'blocks.json']:
        obj = _load_json(cand)
        if isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(v, dict):
                    out[str(k)] = v

    # One file per block
    blocks_dir = root / 'blocks'
    if blocks_dir.exists() and blocks_dir.is_dir():
        for f in sorted(blocks_dir.glob('*.json')):
            obj = _load_json(f)
            if not isinstance(obj, dict):
                continue
            name = str(obj.get('name') or f.stem)
            out[name] = obj

    return out


def merge_blocks(*registries: Dict[str, dict]) -> Dict[str, dict]:
    out: Dict[str, dict] = {}
    for r in registries:
        if not isinstance(r, dict):
            continue
        for k, v in r.items():
            if isinstance(v, dict):
                out[str(k)] = v
    return out


def expand_blocks_in_graph_dict(graph_obj: Dict[str, Any], blocks: Dict[str, dict], *, max_depth: int = 6) -> Dict[str, Any]:
    """Expand block.use nodes inside a WireGraph-like dict."""
    if not isinstance(graph_obj, dict):
        return graph_obj
    if not isinstance(blocks, dict) or not blocks:
        return graph_obj

    g = deep_copy(graph_obj)

    # Normalize lists
    nodes = g.get('nodes')
    edges = g.get('edges')
    if not isinstance(nodes, list) or not isinstance(edges, list):
        return g

    entry = g.get('entry')

    def _find_block_nodes():
        return [n for n in nodes if isinstance(n, dict) and str(n.get('op') or '') == 'block.use']

    for _depth in range(max_depth):
        bnodes = _find_block_nodes()
        if not bnodes:
            break

        # expand one by one (stable)
        for bn in list(bnodes):
            bnid = str(bn.get('id') or '')
            params = bn.get('params') if isinstance(bn.get('params'), dict) else {}
            name = str(params.get('name') or params.get('block') or '').strip()
            if not name or name not in blocks:
                # unknown: leave as-is
                continue

            bdef = blocks.get(name) or {}
            inner = bdef.get('graph') if isinstance(bdef.get('graph'), dict) else None
            io = bdef.get('io') if isinstance(bdef.get('io'), dict) else {}
            ins = io.get('inputs') if isinstance(io.get('inputs'), list) else []
            outs = io.get('outputs') if isinstance(io.get('outputs'), list) else []
            if not isinstance(inner, dict):
                continue

            inner_nodes = inner.get('nodes') if isinstance(inner.get('nodes'), list) else []
            inner_edges = inner.get('edges') if isinstance(inner.get('edges'), list) else []
            inner_entry = str(inner.get('entry') or (inner_nodes[0].get('id') if inner_nodes else ''))

            # Build port maps
            in_map: Dict[str, dict] = {}
            out_map: Dict[str, dict] = {}
            for it in ins:
                if isinstance(it, dict) and it.get('name'):
                    in_map[str(it.get('name'))] = it
            for ot in outs:
                if isinstance(ot, dict) and ot.get('name'):
                    out_map[str(ot.get('name'))] = ot

            def _map_inner_id(iid: str) -> str:
                return f"{bnid}__{iid}"

            # Add inner nodes
            for inn in inner_nodes:
                if not isinstance(inn, dict):
                    continue
                iid = str(inn.get('id') or '')
                if not iid:
                    continue
                newn = deep_copy(inn)
                newn['id'] = _map_inner_id(iid)
                nodes.append(newn)

            # Add inner edges
            for ine in inner_edges:
                if not isinstance(ine, dict):
                    continue
                src = str(ine.get('src') or '')
                dst = str(ine.get('dst') or '')
                if not src or not dst:
                    continue
                newe = deep_copy(ine)
                newe['src'] = _map_inner_id(src)
                newe['dst'] = _map_inner_id(dst)
                edges.append(newe)

            # Rewire external edges
            for e in edges:
                if not isinstance(e, dict):
                    continue
                if str(e.get('dst') or '') == bnid:
                    port = str(e.get('dst_port') or 'in')
                    target = in_map.get(port) or (ins[0] if ins else None)
                    if isinstance(target, dict):
                        e['dst'] = _map_inner_id(str(target.get('node') or inner_entry))
                        e['dst_port'] = str(target.get('port') or 'in')
                if str(e.get('src') or '') == bnid:
                    port = str(e.get('src_port') or 'out')
                    target = out_map.get(port) or (outs[0] if outs else None)
                    if isinstance(target, dict):
                        e['src'] = _map_inner_id(str(target.get('node') or inner_entry))
                        e['src_port'] = str(target.get('port') or 'out')

            # Update entry
            if entry == bnid:
                entry = _map_inner_id(inner_entry)

            # Remove the block node itself
            try:
                nodes.remove(bn)
            except Exception:
                pass

        g['entry'] = entry

    return g
