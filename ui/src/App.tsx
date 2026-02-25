import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import ReactFlow, {
  Background,
  Controls,
  MiniMap,
  addEdge,
  Connection,
  Edge,
  Node,
  ReactFlowInstance,
  useEdgesState,
  useNodesState,
} from "reactflow";

import OpNode, { OpNodeData } from "./OpNode";
import SchemaForm from "./SchemaForm";
import { useHistoryState } from "./history";
import { downloadText, readTextFile, safeJsonParse } from "./io";
import { JsonTreeView } from "./JsonTree";
import { TableView } from "./TableView";
import {
  CatalogOp,
  CategoryStyle,
  Layout,
  ProjectSettings,
  UiCatalog,
  UiPrefs,
  WireEdge,
  WireGraph,
  WireNode,
  BlockRegistry,
  DevPackInfo,
} from "./types";
import { diffJsonPaths, templateFromJsonSchema } from "./utils";

type EdgeData = {
  whenText: string;
  gateText: string;
  srcPort: string;
  dstPort: string;
};

type View = "workflow" | "run" | "settings" | "block" | "packs";


type Snapshot = {
  nodes: Node<OpNodeData>[];
  edges: Edge<EdgeData>[];
  entry: string;
  uiPrefs: UiPrefs;
  blocks: BlockRegistry;
};

const EMPTY_GRAPH: WireGraph = { version: 1, entry: "n0", nodes: [], edges: [] };
const EMPTY_LAYOUT: Layout = { version: 1, nodes: {} };

function defaultProjectSettings(): ProjectSettings {
  return {
    version: 1,
    llm: {
      default: "main",
      profiles: {
        main: { name: "main", provider: "none", model: "", temperature: 0.2, max_output_tokens: 800 },
      },
    },
    vars: {},
    tools: {
      profiles: {},
    },
  };
}

function defaultUiPrefs(): UiPrefs {
  return {
    version: 1,
    categoryStyles: {
      Core: { color: "#2563eb", borderStyle: "solid" },
      LLM: { color: "#7c3aed", borderStyle: "solid" },
      Tools: { color: "#0f766e", borderStyle: "solid" },
      Memory: { color: "#b45309", borderStyle: "solid" },
      Flow: { color: "#6b7280", borderStyle: "dashed" },
      Debug: { color: "#dc2626", borderStyle: "dotted" },
      Blocks: { color: "#0ea5e9", borderStyle: "solid" },
      Other: { color: "#111827", borderStyle: "solid" },
    },
    project: defaultProjectSettings(),
    dev: {
      apiBaseUrl: "http://127.0.0.1:8765",
      autoPortContract: true,
      autoWire: true,
      suggestTransducers: true,
    },
    editor: {
      nodeMode: "simple",
    },
  };
}

function nowRunId() {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}_${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}`;
}

function keyOfSnapshot(s: Snapshot) {
  const slim = {
    entry: s.entry,
    uiPrefs: s.uiPrefs, // small enough
    blocks: Object.keys(s.blocks || {}).sort(),
    nodes: s.nodes.map((n) => ({ id: n.id, p: n.position, d: n.data })),
    edges: s.edges.map((e) => ({ id: e.id, s: e.source, t: e.target, d: e.data })),
  };
  return JSON.stringify(slim);
}

function buildLayout(nodes: Node<any>[]): Layout {
  const out: Layout = { version: 1, nodes: {} };
  for (const n of nodes) out.nodes[n.id] = { x: n.position.x, y: n.position.y };
  return out;
}

function toWireGraph(nodes: Node<OpNodeData>[], edges: Edge<EdgeData>[], entry: string): WireGraph {
  const graphNodes: WireNode[] = nodes.map((n) => {
    const paramsParse = safeJsonParse<Record<string, any>>(n.data.paramsText || "{}");
    return { id: n.id, op: n.data.op, params: paramsParse.ok ? paramsParse.value : {} };
  });
  const graphEdges: WireEdge[] = edges.map((e) => {
    const d = e.data as EdgeData | undefined;
    const we: WireEdge = { src: e.source, dst: e.target };
    if (d?.whenText) we.when = d.whenText;
    // Prefer explicit handle ids if present; fall back to stored edge data.
    const sh = (e as any).sourceHandle as string | undefined;
    const th = (e as any).targetHandle as string | undefined;
    const srcPort = sh || d?.srcPort || "";
    const dstPort = th || d?.dstPort || "";
    if (srcPort) we.src_port = srcPort;
    if (dstPort) we.dst_port = dstPort;
    if (d?.gateText) {
      const gateParse = safeJsonParse<any>(d.gateText);
      we.gate = gateParse.ok ? gateParse.value : d.gateText;
    }
    return we;
  });
  return { version: 1, entry: entry || "n0", nodes: graphNodes, edges: graphEdges };
}

function applyWireToUI(
  wg: WireGraph,
  layout: Layout | undefined,
  catalog: UiCatalog | null,
  uiPrefs: UiPrefs,
  blocks: BlockRegistry
): { nodes: Node<OpNodeData>[]; edges: Edge<EdgeData>[]; entry: string } {
  const toolSpecByName = new Map<string, any>();
  for (const t of catalog?.tools ?? []) {
    if (t?.name) toolSpecByName.set(String(t.name), (t as any).spec);
  }

  function toolNameFromParams(params: any): string {
    if (!params || typeof params !== 'object') return "";
    const prof = params.profile || params.tool_profile;
    if (typeof prof === 'string' && uiPrefs.project.tools?.profiles?.[prof]?.tool) {
      return String(uiPrefs.project.tools.profiles[prof].tool || "");
    }
    const name = params.name || params.tool;
    return typeof name === 'string' ? name : "";
  }

  function dynamicPortsForNode(opName: string, params: any): { inPorts: string[]; outPorts: string[] } {
    const meta = (catalog?.ops ?? []).find((o) => o.name === opName);
    const inPorts = Object.keys(meta?.spec?.in_ports ?? {});
    const outPorts = Object.keys(meta?.spec?.out_ports ?? {});
    if (!inPorts.length) inPorts.push("in");
    if (!outPorts.length) outPorts.push("out");
    // block.use: dynamic ports from macro registry
    if (opName === 'block.use') {
      const bname = (params && typeof params === 'object') ? String((params as any).name || '') : '';
      const bd = (blocks && bname) ? (blocks as any)[bname] : null;
      const ins = bd?.io?.inputs;
      const outs = bd?.io?.outputs;
      const inP: string[] = [];
      const outP: string[] = [];
      if (Array.isArray(ins)) for (const it of ins) if (it && (it as any).name) inP.push(String((it as any).name));
      if (Array.isArray(outs)) for (const ot of outs) if (ot && (ot as any).name) outP.push(String((ot as any).name));
      if (inP.length) { inPorts.length = 0; inPorts.push(...inP); }
      if (outP.length) { outPorts.length = 0; outPorts.push(...outP); }
    }

    // tools.call: add extra output handles based on selected tool outputs.
    if (opName === 'tools.call') {
      const tname = toolNameFromParams(params);
      const ts = tname ? toolSpecByName.get(tname) : null;
      const outs = ts?.outputs;
      if (Array.isArray(outs)) {
        for (const o of outs) {
          if (!o || typeof o !== 'object') continue;
          const nm = String((o as any).name || 'out');
          if (nm && nm !== 'out') {
            const pid = `out.${nm}`;
            if (!outPorts.includes(pid)) outPorts.push(pid);
          }
        }
      }
    }
    return { inPorts, outPorts };
  }

  const nodes: Node<OpNodeData>[] = wg.nodes.map((wn) => {
    const pos = layout?.nodes?.[wn.id] ?? { x: 100 + Math.random() * 240, y: 80 + Math.random() * 240 };
    const meta = (catalog?.ops ?? []).find((o) => o.name === wn.op);
    const cat = meta?.ui?.category || "Other";
    const style = uiPrefs.categoryStyles[cat] || uiPrefs.categoryStyles.Other || { color: "#111827" };
    const label = meta?.ui?.label ?? wn.op;
    const ports = dynamicPortsForNode(wn.op, wn.params ?? {});
    return {
      id: wn.id,
      position: pos,
      type: "opNode",
      data: {
        op: wn.op,
        label,
        category: cat,
        color: style.color,
        borderStyle: style.borderStyle,
        paramsText: JSON.stringify(wn.params ?? {}, null, 2),
        __inPorts: ports.inPorts,
        __outPorts: ports.outPorts,
      },
    };
  });

  const edges: Edge<EdgeData>[] = wg.edges.map((we) => {
    return {
      id: `e${we.src}-${we.dst}-${Math.random().toString(16).slice(2)}`,
      source: we.src,
      target: we.dst,
      sourceHandle: we.src_port || undefined,
      targetHandle: we.dst_port || undefined,
      data: {
        whenText: we.when || "",
        gateText: we.gate ? (typeof we.gate === "string" ? we.gate : JSON.stringify(we.gate, null, 2)) : "",
        srcPort: we.src_port || "",
        dstPort: we.dst_port || "",
      },
    };
  });

  return { nodes, edges, entry: wg.entry || "n0" };
}

function suggestCategory(op: CatalogOp): string {
  const c = op.ui?.category || "Other";
  // normalize common variants
  const low = c.toLowerCase();
  if (low.includes("llm")) return "LLM";
  if (low.includes("core")) return "Core";
  if (low.includes("tool")) return "Tools";
  if (low.includes("memory")) return "Memory";
  if (low.includes("flow")) return "Flow";
  return c || "Other";
}



function dedupeEdgeEvents(events: any[]): any[] {
  const firedKeys = new Set<string>();
  const out: any[] = [];
  for (const ev of events) {
    const t = ev?.type;
    if (t === 'kernel.edge.fired' || t === 'kernel.edge.fire') {
      const src = typeof ev.src === 'string' ? ev.src : '';
      const dst = typeof ev.dst === 'string' ? ev.dst : '';
      const ts = typeof ev.ts === 'string' ? ev.ts : '';
      const sp = typeof ev.src_port === 'string' ? ev.src_port : '';
      const dp = typeof ev.dst_port === 'string' ? ev.dst_port : '';
      const key = `edge:${src}->${dst}:${ts}:${sp}:${dp}`;
      if (t === 'kernel.edge.fired') {
        firedKeys.add(key);
        out.push(ev);
        continue;
      }
      // legacy 'fire': drop if we already saw the canonical 'fired'
      if (firedKeys.has(key)) continue;
      out.push(ev);
      continue;
    }
    out.push(ev);
  }
  return out;
}

function computeRunHighlight(events: any[], idx: number) {
  const touched = new Set<string>();
  let activeNodeId: string | null = null;
  let lastEdge: { src: string; dst: string; kind: 'fired' | 'blocked' } | null = null;
  let lastMessage: any | null = null;

  const upto = Math.max(0, Math.min(idx, events.length - 1));
  for (let i = 0; i <= upto; i++) {
    const ev = events[i];
    const t = ev?.type;
    if (!t) continue;
    if (t === 'kernel.node.start' || t === 'kernel.node.end') {
      if (typeof ev.node_id === 'string') {
        activeNodeId = ev.node_id;
        touched.add(ev.node_id);
      }
    }
    if (t === 'kernel.edge.fired' || t === 'kernel.edge.fire' || t === 'kernel.edge.blocked') {
      if (typeof ev.src === 'string' && typeof ev.dst === 'string') {
        lastEdge = { src: ev.src, dst: ev.dst, kind: t.endsWith('blocked') ? 'blocked' : 'fired' };
        touched.add(ev.src);
        touched.add(ev.dst);
      }
    }
    if (t === 'kernel.message') {
      lastMessage = ev?.message ?? null;
      if (typeof ev.node_id === 'string') touched.add(ev.node_id);
    }
  }

  return {
    activeNodeId,
    touchedNodeIds: Array.from(touched),
    lastEdge,
    lastMessage,
  };
}

export default function App() {
  const [view, setView] = useState<View>("workflow");
  const [catalog, setCatalog] = useState<UiCatalog | null>(null);
  const [uiHints, setUiHints] = useState<any>(null);
  const [hoverOp, setHoverOp] = useState<CatalogOp | null>(null);
  const [status, setStatus] = useState<string>("");

  // Run viewer (events.ndjson)
  const [runEvents, setRunEvents] = useState<any[]>([]);
  const [runIndex, setRunIndex] = useState<number>(0);
  const [runPlaying, setRunPlaying] = useState<boolean>(false);
  const [runFilter, setRunFilter] = useState<string>("");
  const [runTypeFilter, setRunTypeFilter] = useState<string>("");
  const [runListOpen, setRunListOpen] = useState<boolean>(true);

  // Dev-run (optional HTTP bridge)
  const [devArmed, setDevArmed] = useState<boolean>(false);
  const [devInputText, setDevInputText] = useState<string>("");
  const [devExportArtifacts, setDevExportArtifacts] = useState<boolean>(true);
  const [devRunning, setDevRunning] = useState<boolean>(false);
  const [devLastOutput, setDevLastOutput] = useState<string>("");
  const [devLastOutputJson, setDevLastOutputJson] = useState<any | null>(null);
  const [devLastState, setDevLastState] = useState<any | null>(null);
  const [devLastIssues, setDevLastIssues] = useState<any[]>([]);

  // BlockBux Studio: outputs
  const [outputsTab, setOutputsTab] = useState<'text' | 'json' | 'table' | 'messages' | 'state'>('text');
  const [jsonSource, setJsonSource] = useState<'last_message' | 'state'>('last_message');
  const [selectedMsgIdx, setSelectedMsgIdx] = useState<number | null>(null);
  const [studioPicked, setStudioPicked] = useState<{ path: string; value: any; sourceNodeId: string | null; as: 'data.text/v1' | 'data.json/v1' } | null>(null);

  // BlockBux Studio: packs
  const [packs, setPacks] = useState<DevPackInfo[] | null>(null);
  const [packsLoading, setPacksLoading] = useState<boolean>(false);
  const [packsQuery, setPacksQuery] = useState<string>("");
  const [packsShowAll, setPacksShowAll] = useState<boolean>(false);

  // BlockBux Studio: project write (blocks persistence)
  const [devWriteArmed, setDevWriteArmed] = useState<boolean>(false);

  // Suggest edges (UI assistant)
  const [suggestOpen, setSuggestOpen] = useState<boolean>(false);
  const [suggestMode, setSuggestMode] = useState<'selected-source' | 'selected-target' | 'all'>('selected-source');
  const [suggestDirectOnly, setSuggestDirectOnly] = useState<boolean>(false);
  const [suggestMaxChain, setSuggestMaxChain] = useState<number>(2);
  const [suggestCategoryFilter, setSuggestCategoryFilter] = useState<string>('');
  const [suggestSelectedIds, setSuggestSelectedIds] = useState<Set<string>>(() => new Set());
  const [suggestUiMode, setSuggestUiMode] = useState<'normal' | 'expert'>('normal');
  const [suggestApplyLimit, setSuggestApplyLimit] = useState<number>(10);
  const [suggestShowPreview, setSuggestShowPreview] = useState<boolean>(true);
  const [suggestShowDiffDetails, setSuggestShowDiffDetails] = useState<boolean>(false);

  // Settings safety: require an explicit confirmation before editing tool profiles/state.
  const [toolsArmed, setToolsArmed] = useState<boolean>(false);
  const [toolProfileDrafts, setToolProfileDrafts] = useState<Record<string, string>>({});

  const runTimerRef = useRef<number | null>(null);
  const [runHighlight, setRunHighlight] = useState<{
    activeNodeId: string | null;
    touchedNodeIds: string[];
    lastEdge: { src: string; dst: string; kind: "fired" | "blocked" } | null;
    lastMessage: any | null;
  }>({ activeNodeId: null, touchedNodeIds: [], lastEdge: null, lastMessage: null });

  const [uiPrefs, setUiPrefs] = useState<UiPrefs>(() => defaultUiPrefs());
  const [blocks, setBlocks] = useState<BlockRegistry>({});
  const [blockEdit, setBlockEdit] = useState<{ name: string; main: Snapshot } | null>(null);
  const [entry, setEntry] = useState<string>("n0");

  const [nodes, setNodes, onNodesChange] = useNodesState<OpNodeData>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<EdgeData>([]);

  const [selectedNode, setSelectedNode] = useState<Node<OpNodeData> | null>(null);
  const [selectedEdge, setSelectedEdge] = useState<Edge<EdgeData> | null>(null);
  const rf = useRef<ReactFlowInstance | null>(null);

  const initialSnapshot: Snapshot = useMemo(
    () => ({ nodes: [], edges: [], entry: "n0", uiPrefs: defaultUiPrefs(), blocks: {} }),
    []
  );
  const hist = useHistoryState<Snapshot>(initialSnapshot, keyOfSnapshot);
  const applyingHistoryRef = useRef(false);
  const debounceRef = useRef<number | null>(null);

  // Keyboard shortcuts (Undo/Redo)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const isMod = e.metaKey || e.ctrlKey;
      if (!isMod) return;
      const k = (e.key || "").toLowerCase();
      if (k === "z") {
        e.preventDefault();
        if (e.shiftKey) hist.redo();
        else hist.undo();
      } else if (k === "y") {
        e.preventDefault();
        hist.redo();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [hist]);

  // synchronize present snapshot -> UI states
  useEffect(() => {
    if (applyingHistoryRef.current) return;
    // if snapshot differs, apply
    const s = hist.present;
    applyingHistoryRef.current = true;
    setNodes(s.nodes);
    setEdges(s.edges);
    setEntry(s.entry);
    setUiPrefs(s.uiPrefs);
    setBlocks(s.blocks || {});
    setSelectedNode(null);
    setSelectedEdge(null);
    window.setTimeout(() => (applyingHistoryRef.current = false), 0);
  }, [hist.present, setNodes, setEdges]);

  // debounce push to history on state changes
  const currentSnapshot: Snapshot = useMemo(
    () => ({ nodes, edges, entry, uiPrefs, blocks }),
    [nodes, edges, entry, uiPrefs, blocks]
  );

  useEffect(() => {
    if (applyingHistoryRef.current) return;
    if (debounceRef.current) window.clearTimeout(debounceRef.current);
    debounceRef.current = window.setTimeout(() => {
      hist.push(currentSnapshot);
      debounceRef.current = null;
    }, 250);
    return () => {
      if (debounceRef.current) window.clearTimeout(debounceRef.current);
    };
  }, [currentSnapshot, hist]);

  // Run replay: derive highlights from events
  useEffect(() => {
    if (!runEvents.length) {
      setRunHighlight({ activeNodeId: null, touchedNodeIds: [], lastEdge: null, lastMessage: null });
      return;
    }
    setRunHighlight(computeRunHighlight(runEvents, runIndex));
  }, [runEvents, runIndex]);

  // Run replay: autoplay
  useEffect(() => {
    if (runTimerRef.current) {
      window.clearInterval(runTimerRef.current);
      runTimerRef.current = null;
    }
    if (!runPlaying) return;
    if (!runEvents.length) return;
    runTimerRef.current = window.setInterval(() => {
      setRunIndex((i) => {
        const next = Math.min(i + 1, runEvents.length - 1);
        if (next === i) setRunPlaying(false);
        return next;
      });
    }, 500);
    return () => {
      if (runTimerRef.current) {
        window.clearInterval(runTimerRef.current);
        runTimerRef.current = null;
      }
    };
  }, [runPlaying, runEvents]);

  const opsByCategory = useMemo(() => {
    const ops = catalog?.ops ?? [];
    const m = new Map<string, CatalogOp[]>();
    for (const op of ops) {
      const cat = suggestCategory(op);
      if (!m.has(cat)) m.set(cat, []);
      m.get(cat)!.push(op);
    }
    for (const [k, v] of m.entries()) v.sort((a, b) => (a.ui?.label ?? a.name).localeCompare(b.ui?.label ?? b.name));
    return Array.from(m.entries()).sort((a, b) => a[0].localeCompare(b[0]));
  }, [catalog]);

  const availableTools = useMemo(() => {
    const xs = (catalog?.tools ?? []).map((t: any) => String(t?.name)).filter(Boolean);
    xs.sort((a, b) => a.localeCompare(b));
    return xs;
  }, [catalog]);


const messageEvents = useMemo(() => {
  const xs: Array<{ i: number; node_id: string; message: any; ev: any }> = [];
  for (let i = 0; i < (runEvents || []).length; i++) {
    const ev = (runEvents as any)[i];
    if (ev?.type === "kernel.message" && ev?.message && typeof ev?.node_id === "string") {
      xs.push({ i, node_id: String(ev.node_id), message: ev.message, ev });
    }
  }
  return xs;
}, [runEvents]);

useEffect(() => {
  if (!messageEvents.length) {
    if (selectedMsgIdx !== null) setSelectedMsgIdx(null);
    return;
  }
  if (selectedMsgIdx === null || selectedMsgIdx < 0 || selectedMsgIdx >= messageEvents.length) {
    setSelectedMsgIdx(messageEvents.length - 1);
  }
}, [messageEvents.length, selectedMsgIdx]);

function messageSchema(wire: any): string {
  try {
    const p = wire?.payload;
    if (!p) return "";
    if (p.kind === "structured") return String(p.schema || p.schema_uri || "");
    return String(p.kind || "");
  } catch {
    return "";
  }
}

function eventShortLabel(ev: any): string {
  const t = String(ev?.type || "");
  if (t === "kernel.node.start") return `node:start ${ev?.node_id || ""}`;
  if (t === "kernel.node.end") return `node:end ${ev?.node_id || ""}`;
  if (t === "kernel.edge.fire" || t === "kernel.edge.fired") return `edge:fire ${ev?.src || ""}→${ev?.dst || ""}`;
  if (t === "kernel.edge.blocked") return `edge:blocked ${ev?.src || ""}→${ev?.dst || ""}`;
  if (t === "kernel.message") {
    const sch = messageSchema(ev?.message);
    return `msg ${ev?.node_id || ""} ${sch || ""}`.trim();
  }
  if (t === "output.text") return "output.text";
  if (t === "output.json") return "output.json";
  if (t === "debug.tap") return `tap ${ev?.label || ""}`.trim();
  if (t === "transduce.extract") return `extract ${ev?.as || ""}`.trim();
  return t || "event";
}

function seemsTable(v: any): boolean {
  if (!Array.isArray(v)) return false;
  if (!v.length) return false;
  return v.every((it) => it && typeof it === "object" && !Array.isArray(it));
}

  const nodeTypes = useMemo(() => ({ opNode: OpNode }), []);

  function normalizeId(prefix: string) {
    const used = new Set(nodes.map((n) => n.id));
    let i = used.size;
    while (used.has(`${prefix}${i}`)) i++;
    return `${prefix}${i}`;
  }

  function styleForCategory(cat: string): CategoryStyle {
    return uiPrefs.categoryStyles[cat] || uiPrefs.categoryStyles.Other || { color: "#111827", borderStyle: "solid" };
  }

  function opMeta(opName: string): CatalogOp | undefined {
    return (catalog?.ops ?? []).find((o) => o.name === opName);
  }

  function portByName(ports: any, name: string): { name: string; schemas: string[]; kinds: string[] } | null {
    if (!ports || typeof ports !== "object") return null;
    const p = ports[name];
    if (!p || typeof p !== "object") return null;
    const schemas = Array.isArray(p.schemas) ? p.schemas.map(String) : [];
    const kinds = Array.isArray(p.kinds) ? p.kinds.map(String) : [];
    return { name, schemas, kinds };
  }

  function toolSpecByName(toolName: string): any | null {
    const t = (catalog?.tools ?? []).find((x: any) => String(x?.name) === String(toolName));
    return (t as any)?.spec ?? null;
  }

  function toolNameFromParams(paramsText: string): string {
    const parsed = safeJsonParse<any>(paramsText || "{}");
    if (!parsed.ok) return "";
    const params = parsed.value;
    const prof = params?.profile || params?.tool_profile;
    if (typeof prof === 'string') {
      const p = uiPrefs.project.tools?.profiles?.[prof];
      if (p?.tool) return String(p.tool);
    }
    const name = params?.name || params?.tool;
    return typeof name === 'string' ? name : "";
  }

  function dynamicOutPortInfo(opName: string, paramsText: string, portName: string): { name: string; schemas: string[]; kinds: string[] } | null {
    const meta = opMeta(opName);
    // First: explicit out_ports from OpSpec.
    const fromSpec = portByName(meta?.spec?.out_ports, portName);
    if (fromSpec) {
      // tools.call out has empty schema by design; we may enrich below.
      if (opName !== 'tools.call' || portName !== 'out') return fromSpec;
    }
    if (opName !== 'tools.call') return fromSpec;

    const tname = toolNameFromParams(paramsText);
    const ts = tname ? toolSpecByName(tname) : null;
    const outs = ts?.outputs;
    if (!Array.isArray(outs) || !outs.length) return fromSpec;

    // Primary out: first declared output schemas.
    if (portName === 'out') {
      const o0 = outs.find((o: any) => String(o?.name || 'out') === 'out') ?? outs[0];
      const schemas = Array.isArray(o0?.schemas) ? o0.schemas.map(String) : [];
      const kinds = Array.isArray(o0?.kinds) ? o0.kinds.map(String) : ['structured'];
      return { name: 'out', schemas, kinds };
    }
    // Named outputs: out.<name>
    if (portName.startsWith('out.')) {
      const nm = portName.slice('out.'.length);
      const o = outs.find((x: any) => String(x?.name || 'out') === nm);
      if (o) {
        const schemas = Array.isArray(o?.schemas) ? o.schemas.map(String) : [];
        const kinds = Array.isArray(o?.kinds) ? o.kinds.map(String) : ['structured'];
        return { name: portName, schemas, kinds };
      }
    }
    return fromSpec;
  }

  function schemaIntersection(a: string[], b: string[]) {
    const A = new Set((a || []).map(String));
    return (b || []).map(String).filter((s) => A.has(s));
  }

  function suggestedPortContract(sourceId: string, targetId: string, srcPort: string, dstPort: string): { gateText: string; srcPort: string; dstPort: string } | null {
    const srcNode = nodes.find((n) => n.id === sourceId);
    const dstNode = nodes.find((n) => n.id === targetId);
    if (!srcNode || !dstNode) return null;
    const dst = opMeta(dstNode.data.op);
    const srcOut = dynamicOutPortInfo(srcNode.data.op, srcNode.data.paramsText, srcPort || 'out');
    const dstIn = portByName(dst?.spec?.in_ports, dstPort || 'in') || portByName(dst?.spec?.in_ports, 'in');
    if (!srcOut || !dstIn) return null;
    // Heuristic: only auto-gate if there is an explicit schema overlap.
    const overlap = schemaIntersection(srcOut.schemas, dstIn.schemas);
    if (!overlap.length) return null;
    // Important: if the user connected a non-primary src_port (e.g. out.result),
    // tell the gate to validate that specific bundle channel.
    const gate: any = { type: "port_contract", mode: "block", set_primary: "matched" };
    if (srcPort && srcPort !== 'out') gate.input = srcPort;
    return { gateText: JSON.stringify(gate, null, 2), srcPort: srcOut.name, dstPort: dstIn.name };
  }

  function mainProducedKey(opName: string): string {
    // Heuristic: which returned key is likely to be useful to downstream wiring.
    if (opName === 'tools.call') return 'result';
    if (opName.startsWith('llm.')) return 'text';
    if (opName.startsWith('prompt.')) return 'text';
    if (opName.startsWith('memory.search')) return 'text';
    if (opName === 'guards.json_parse') return 'json';
    if (opName.startsWith('transduce.')) return 'text';
    return 'result';
  }

  function ensureJsonObject(p: any): any {
    if (!p || typeof p !== 'object') return {};
    return p;
  }

  function updateNodeParams(nodeId: string, fn: (params: any) => any) {
    setNodes((nds) =>
      nds.map((n) => {
        if (n.id !== nodeId) return n;
        const parsed = safeJsonParse<any>(n.data.paramsText || '{}');
        if (!parsed.ok) return n;
        const nextParams = fn(parsed.value);
        return { ...n, data: { ...n.data, paramsText: JSON.stringify(nextParams ?? {}, null, 2) } };
      })
    );
  }

  function ensureOutMapping(nodeId: string, key: string, destPath: string) {
    updateNodeParams(nodeId, (p0) => {
      const p = ensureJsonObject(p0);
      const out = ensureJsonObject(p.out);
      if (out[key]) return p;
      out[key] = destPath;
      return { ...p, out };
    });
  }

  function ensureParam(nodeId: string, field: string, value: any) {
    updateNodeParams(nodeId, (p0) => {
      const p = ensureJsonObject(p0);
      if (p[field] !== undefined && p[field] !== null && String(p[field]).trim() !== '') return p;
      return { ...p, [field]: value };
    });
  }

  function ensureToolArg(nodeId: string, argKey: string, value: any) {
    updateNodeParams(nodeId, (p0) => {
      const p = ensureJsonObject(p0);
      const args = ensureJsonObject(p.args);
      if (args[argKey] !== undefined && args[argKey] !== null && String(args[argKey]).trim() !== '') return p;
      args[argKey] = value;
      return { ...p, args };
    });
  }

  function autoWireAfterConnectResolved(sourceId: string, sourceOp: string, targetId: string, targetOp: string, srcPort: string, dstPort: string) {
    let srcKey = mainProducedKey(sourceOp);
    if (srcPort === 'out.result') srcKey = 'result';
    else if (srcPort && srcPort.startsWith('out.')) srcKey = srcPort.slice(4);
    else if (srcPort === 'out') srcKey = mainProducedKey(sourceOp);

    const srcVar = `vars.${sourceId}.${srcKey}`;

    // 1) Ensure the source writes its main output to a stable per-node var.
    // Special cases: if the target is an output sink, route to state output directly.
    if (targetOp === 'output.text') {
      ensureOutMapping(sourceId, srcKey, 'output.text');
      setStatus(`Auto-wire: ${sourceId}.${srcKey} -> output.text`);
      return;
    }
    if (targetOp === 'output.json') {
      ensureOutMapping(sourceId, srcKey, 'output.json');
      setStatus(`Auto-wire: ${sourceId}.${srcKey} -> output.json`);
      return;
    }
    ensureOutMapping(sourceId, srcKey, srcVar);

    const refDollar = `$${srcVar}`;
    const refPath = srcVar;

    // 2) Best-effort destination param wiring.
    if (targetOp === 'llm.prompt') {
      // llm.prompt reads dotted path from_env
      ensureParam(targetId, 'from_env', refPath);
      setStatus(`Auto-wire: llm.prompt.from_env = ${refPath}`);
      return;
    }
    if (targetOp === 'llm.chat') {
      // llm.chat resolves $path for user_prompt
      ensureParam(targetId, 'user_prompt', refDollar);
      setStatus(`Auto-wire: llm.chat.user_prompt = ${refDollar}`);
      return;
    }
    if (targetOp === 'memory.search' || targetOp === 'memory.embed_search' || targetOp === 'memory.hybrid_search') {
      // memory.*_search reads query
      ensureParam(targetId, 'query', refDollar);
      setStatus(`Auto-wire: ${targetOp}.query = ${refDollar}`);
      return;
    }
    if (targetOp === 'memory.add' || targetOp === 'memory.embed_add') {
      ensureParam(targetId, 'text', refDollar);
      setStatus(`Auto-wire: ${targetOp}.text = ${refDollar}`);
      return;
    }
    if (targetOp === 'prompt.save') {
      // prompt.save uses from_env dotted path
      ensureParam(targetId, 'from_env', refPath);
      setStatus(`Auto-wire: prompt.save.from_env = ${refPath}`);
      return;
    }
    if (targetOp === 'prompt.edit') {
      ensureParam(targetId, 'from_env', refPath);
      setStatus(`Auto-wire: prompt.edit.from_env = ${refPath}`);
      return;
    }
    if (targetOp === 'prompt.compose') {
      // prompt.compose can pull from env parts
      updateNodeParams(targetId, (p0) => {
        const p = ensureJsonObject(p0);
        const parts = (() => { const x = p.parts; return Array.isArray(x) ? x.slice() : []; })();
        const already = parts.some((it:any)=> it && typeof it==='object' && String(it.env||'')===refPath);
        if (already) return p;
        parts.push({ env: refPath });
        return { ...p, parts };
      });
      setStatus(`Auto-wire: prompt.compose.parts += {env: ${refPath}}`);
      return;
    }
    if (targetOp === 'guards.json_parse') {
      ensureParam(targetId, 'source', refPath);
      setStatus(`Auto-wire: guards.json_parse.source = ${refPath}`);
      return;
    }
    if (targetOp === 'tools.call') {
      // Common convention: tool arg 'prompt'
      ensureToolArg(targetId, 'prompt', refDollar);
      setStatus(`Auto-wire: tools.call.args.prompt = ${refDollar}`);
      return;
    }
    if (targetOp === 'transduce.to_text' || targetOp === 'transduce.parse_json') {
      // These transducers select a MessageBundle channel by name.
      if (srcPort && srcPort !== 'out') {
        ensureParam(targetId, 'input', srcPort);
        setStatus(`Auto-wire: ${targetOp}.input = ${srcPort}`);
      }
      return;
    }
  }

  function autoWireAfterConnect(sourceId: string, targetId: string, srcPort: string, dstPort: string) {
    const srcNode = nodes.find((n) => n.id === sourceId);
    const dstNode = nodes.find((n) => n.id === targetId);
    if (!srcNode || !dstNode) return;
    autoWireAfterConnectResolved(sourceId, srcNode.data.op, targetId, dstNode.data.op, srcPort, dstPort);
  }

  function findOneHopTransducer(sourceId: string, targetId: string, srcPort: string, dstPort: string): string | null {
    const srcNode = nodes.find((n) => n.id === sourceId);
    const dstNode = nodes.find((n) => n.id === targetId);
    if (!srcNode || !dstNode) return null;
    const dst = opMeta(dstNode.data.op);
    const srcOut = dynamicOutPortInfo(srcNode.data.op, srcNode.data.paramsText, srcPort || 'out');
    const dstIn = portByName(dst?.spec?.in_ports, dstPort || 'in') || portByName(dst?.spec?.in_ports, 'in');
    if (!srcOut || !dstIn) return null;

    const ops = catalog?.ops ?? [];
    const transducers = ops.filter((o) => (o.ui?.category || '').toLowerCase().includes('transducer') || o.name.startsWith('transduce.'));
    for (const t of transducers) {
      const inP = portByName(t.spec?.in_ports, 'in');
      const outP = portByName(t.spec?.out_ports, 'out');
      if (!inP || !outP) continue;
      const okIn = schemaIntersection(srcOut.schemas, inP.schemas).length > 0;
      const okOut = schemaIntersection(outP.schemas, dstIn.schemas).length > 0;
      if (okIn && okOut) return t.name;
    }
    return null;
  }


  function findTransducerChain(sourceId: string, targetId: string, srcPort: string, dstPort: string, maxHops: number = 2): string[] | null {
    const srcNode = nodes.find((n) => n.id === sourceId);
    const dstNode = nodes.find((n) => n.id === targetId);
    if (!srcNode || !dstNode) return null;

    const dst = opMeta(dstNode.data.op);
    const srcOut = dynamicOutPortInfo(srcNode.data.op, srcNode.data.paramsText, srcPort || 'out');
    const dstIn = portByName(dst?.spec?.in_ports, dstPort || 'in') || portByName(dst?.spec?.in_ports, 'in');
    if (!srcOut || !dstIn) return null;

    const ops = catalog?.ops ?? [];
    const transducers = ops.filter((o) => (o.ui?.category || '').toLowerCase().includes('transducer') || o.name.startsWith('transduce.'));

    type T = { name: string; inSchemas: string[]; outSchemas: string[] };
    const ts: T[] = [];
    for (const tr of transducers) {
      const inP = portByName(tr.spec?.in_ports, 'in');
      const outP = portByName(tr.spec?.out_ports, 'out');
      if (!inP || !outP) continue;
      const ins = (inP.schemas || []).filter(Boolean) as string[];
      const outs = (outP.schemas || []).filter(Boolean) as string[];
      if (!ins.length || !outs.length) continue;
      ts.push({ name: tr.name, inSchemas: ins, outSchemas: outs });
    }

    const startSchemas = new Set((srcOut.schemas || []).filter(Boolean) as string[]);
    const goalSchemas = new Set((dstIn.schemas || []).filter(Boolean) as string[]);
    if (!startSchemas.size || !goalSchemas.size) return null;

    // BFS over schemas up to maxHops transducers.
    type Node = { schemas: Set<string>; path: string[] };
    const q: Node[] = [{ schemas: startSchemas, path: [] }];
    const seen = new Set<string>();

    function keyOf(s: Set<string>, depth: number) {
      return `${depth}::${Array.from(s).sort().join('|')}`;
    }

    for (let depth = 0; depth < maxHops; depth++) {
      const nextQ: Node[] = [];
      for (const cur of q) {
        const k = keyOf(cur.schemas, cur.path.length);
        if (seen.has(k)) continue;
        seen.add(k);

        for (const tr of ts) {
          const okIn = schemaIntersection(Array.from(cur.schemas), tr.inSchemas).length > 0;
          if (!okIn) continue;
          const newSchemas = new Set<string>(tr.outSchemas);
          const newPath = cur.path.concat(tr.name);
          // goal?
          const okGoal = schemaIntersection(Array.from(newSchemas), Array.from(goalSchemas)).length > 0;
          if (okGoal) return newPath;
          nextQ.push({ schemas: newSchemas, path: newPath });
        }
      }
      q.splice(0, q.length, ...nextQ);
    }
    return null;
  }

  
  type EdgeSuggestion = {
    id: string;
    src: string;
    dst: string;
    srcPort: string;
    dstPort: string;
    chain: string[]; // transducer ops to insert (may be empty)
    score: number;
    direct: boolean;
    srcCat: string;
    dstCat: string;
    overlapSchemas: string[];
    explain: string;
  };

  function existingEdgeBetween(src: string, dst: string): boolean {
    return edges.some((e) => e.source === src && e.target === dst);
  }

  function findTransducerChainWithProof(
    sourceId: string,
    targetId: string,
    srcPort: string,
    dstPort: string,
    maxHops: number = 2
  ): { chain: string[]; proof: { op: string; inOverlap: string[]; outSchemas: string[] }[]; startSchemas: string[]; goalSchemas: string[] } | null {
    const srcNode = nodes.find((n) => n.id === sourceId);
    const dstNode = nodes.find((n) => n.id === targetId);
    if (!srcNode || !dstNode) return null;

    const dst = opMeta(dstNode.data.op);
    const srcOut = dynamicOutPortInfo(srcNode.data.op, srcNode.data.paramsText, srcPort || 'out');
    const dstIn = portByName(dst?.spec?.in_ports, dstPort || 'in') || portByName(dst?.spec?.in_ports, 'in');
    if (!srcOut || !dstIn) return null;

    const ops = catalog?.ops ?? [];
    const transducers = ops.filter((o) => (o.ui?.category || '').toLowerCase().includes('transducer') || o.name.startsWith('transduce.'));

    type T = { name: string; inSchemas: string[]; outSchemas: string[] };
    const ts: T[] = [];
    const byName = new Map<string, T>();
    for (const tr of transducers) {
      const inP = portByName(tr.spec?.in_ports, 'in');
      const outP = portByName(tr.spec?.out_ports, 'out');
      if (!inP || !outP) continue;
      const ins = (inP.schemas || []).filter(Boolean) as string[];
      const outs = (outP.schemas || []).filter(Boolean) as string[];
      if (!ins.length || !outs.length) continue;
      const t: T = { name: tr.name, inSchemas: ins, outSchemas: outs };
      ts.push(t);
      byName.set(t.name, t);
    }

    const startSchemas = Array.from(new Set((srcOut.schemas || []).filter(Boolean) as string[]));
    const goalSchemas = Array.from(new Set((dstIn.schemas || []).filter(Boolean) as string[]));
    if (!startSchemas.length || !goalSchemas.length) return null;

    // BFS over schema sets; store backpointers for proof.
    type Node = { schemas: Set<string>; path: string[] };
    const q: Node[] = [{ schemas: new Set(startSchemas), path: [] }];
    const seen = new Set<string>();

    function keyOf(s: Set<string>, depth: number) {
      return `${depth}::${Array.from(s).sort().join('|')}`;
    }

    for (let depth = 0; depth < maxHops; depth++) {
      const nextQ: Node[] = [];
      for (const cur of q) {
        const k = keyOf(cur.schemas, cur.path.length);
        if (seen.has(k)) continue;
        seen.add(k);

        for (const tr of ts) {
          const inOv = schemaIntersection(Array.from(cur.schemas), tr.inSchemas);
          if (!inOv.length) continue;
          const newSchemas = new Set<string>(tr.outSchemas);
          const newPath = cur.path.concat(tr.name);
          const okGoal = schemaIntersection(Array.from(newSchemas), goalSchemas).length > 0;
          if (okGoal) {
            const proof: { op: string; inOverlap: string[]; outSchemas: string[] }[] = [];
            let curSchemas = new Set<string>(startSchemas);
            for (const op of newPath) {
              const t = byName.get(op);
              if (!t) continue;
              const inOverlap = schemaIntersection(Array.from(curSchemas), t.inSchemas);
              proof.push({ op, inOverlap, outSchemas: t.outSchemas.slice() });
              curSchemas = new Set<string>(t.outSchemas);
            }
            return { chain: newPath, proof, startSchemas, goalSchemas };
          }
          nextQ.push({ schemas: newSchemas, path: newPath });
        }
      }
      q.splice(0, q.length, ...nextQ);
    }
    return null;
  }

  function computeEdgeSuggestions(
    mode: 'selected-source' | 'selected-target' | 'all',
    opts?: { directOnly?: boolean; maxChain?: number; category?: string | null }
  ): EdgeSuggestion[] {
    if (!catalog) return [];
    const srcFilter = (mode === 'selected-source' && selectedNode) ? selectedNode.id : null;
    const dstFilter = (mode === 'selected-target' && selectedNode) ? selectedNode.id : null;
    const directOnly = !!opts?.directOnly;
    const maxChain = typeof opts?.maxChain === 'number' ? opts!.maxChain! : 2;
    const catFilter = opts?.category || null;

    const out: EdgeSuggestion[] = [];

    for (const s of flowNodes) {
      if (srcFilter && s.id !== srcFilter) continue;
      for (const t of flowNodes) {
        if (s.id === t.id) continue;
        if (dstFilter && t.id !== dstFilter) continue;
        if (existingEdgeBetween(s.id, t.id)) continue;

        const srcPorts = (s.data.__outPorts && s.data.__outPorts.length) ? s.data.__outPorts : ['out'];
        const dstPorts = (t.data.__inPorts && t.data.__inPorts.length) ? t.data.__inPorts : ['in'];

        const srcCat = String((s.data as any).category || 'Other');
        const dstCat = String((t.data as any).category || 'Other');
        if (catFilter && dstCat !== catFilter) continue;

        for (const sp of srcPorts) {
          for (const dp of dstPorts) {
            // Direct compatibility?
            const auto = suggestedPortContract(s.id, t.id, sp, dp);
            if (auto) {
              const srcNode = nodes.find((n) => n.id === s.id);
              const dstNode = nodes.find((n) => n.id === t.id);
              const dstMeta = dstNode ? opMeta(dstNode.data.op) : null;
              const srcOut = srcNode ? dynamicOutPortInfo(srcNode.data.op, srcNode.data.paramsText, sp || 'out') : null;
              const dstIn = dstMeta ? (portByName(dstMeta.spec?.in_ports, dp || 'in') || portByName(dstMeta.spec?.in_ports, 'in')) : null;
              const overlapSchemas = (srcOut && dstIn) ? schemaIntersection(srcOut.schemas, dstIn.schemas) : [];
              const base = 100;
              const bonus = (sp === 'out' ? 5 : sp === 'out.result' ? 3 : 0) + (dp === 'in' ? 5 : 0);
              out.push({
                id: `S:${s.id}:${sp}->${t.id}:${dp}`,
                src: s.id,
                dst: t.id,
                srcPort: sp,
                dstPort: dp,
                chain: [],
                score: base + bonus,
                direct: true,
                srcCat,
                dstCat,
                overlapSchemas,
                explain: overlapSchemas.length ? `Direct: overlap schemas: ${overlapSchemas.slice(0, 6).join(', ')}` : 'Direct: schemas overlap',
              });
              continue;
            }

            if (directOnly) continue;
            if (maxChain <= 0) continue;

            // Try transducer chain (<=2 hops)
            if (uiPrefs.dev?.suggestTransducers ?? true) {
              const found = findTransducerChainWithProof(s.id, t.id, sp, dp, Math.min(2, maxChain));
              const chain = found?.chain;
              if (chain && chain.length) {
                const base = chain.length === 1 ? 80 : 60;
                const bonus = (sp === 'out' ? 4 : sp === 'out.result' ? 2 : 0) + (dp === 'in' ? 4 : 0);
                const overlapSchemas = (found?.goalSchemas && found?.proof?.length)
                  ? schemaIntersection(found.proof[found.proof.length - 1].outSchemas, found.goalSchemas)
                  : [];
                const explain = found
                  ? `Via transducers: ${chain.join(' → ')}. Start: ${found.startSchemas.slice(0, 4).join(', ')}. Goal: ${found.goalSchemas.slice(0, 4).join(', ')}.`
                  : `Via transducers: ${chain.join(' → ')}`;
                out.push({
                  id: `T:${s.id}:${sp}->${t.id}:${dp}:${chain.join('+')}`,
                  src: s.id,
                  dst: t.id,
                  srcPort: sp,
                  dstPort: dp,
                  chain,
                  score: base + bonus,
                  direct: false,
                  srcCat,
                  dstCat,
                  overlapSchemas,
                  explain,
                });
              }
            }
          }
        }
      }
    }

    out.sort((a, b) => b.score - a.score);
    return out.slice(0, 80);
  }

  type ApplyBatchReport = { applied: number; skipped: number; nodesAdded: number; edgesAdded: number; gatesAdded: number };

  function countGateForEdge(sid: string, tid: string, sp: string, dp: string, expert: boolean): number {
    if (!expert) return 0;
    if (!(uiPrefs.dev?.autoPortContract ?? true)) return 0;
    const auto = suggestedPortContract(sid, tid, sp, dp);
    return auto?.gateText ? 1 : 0;
  }

  function planSuggestion(sug: EdgeSuggestion, expert: boolean): { nodes: number; edges: number; gates: number } {
    if (!sug.chain.length) {
      const gates = countGateForEdge(sug.src, sug.dst, sug.srcPort || 'out', sug.dstPort || 'in', expert);
      return { nodes: 0, edges: 1, gates };
    }
    const k = sug.chain.length;
    let gates = 0;
    // Approximate gate count (same contract logic as apply): src->mid, mid->mid, mid->dst
    gates += countGateForEdge(sug.src, '__mid__', sug.srcPort || 'out', 'in', expert);
    for (let i = 0; i < Math.max(0, k - 1); i++) gates += countGateForEdge('__mid__', '__mid__', 'out', 'in', expert);
    gates += countGateForEdge('__mid__', sug.dst, 'out', sug.dstPort || 'in', expert);
    return { nodes: k, edges: k + 1, gates };
  }

  function planSuggestions(sugs: EdgeSuggestion[], expert: boolean): { nodes: number; edges: number; gates: number } {
    let nodesN = 0,
      edgesN = 0,
      gatesN = 0;
    for (const s of sugs) {
      const p = planSuggestion(s, expert);
      nodesN += p.nodes;
      edgesN += p.edges;
      gatesN += p.gates;
    }
    return { nodes: nodesN, edges: edgesN, gates: gatesN };
  }

  function applyEdgeSuggestionsBatch(sugs: EdgeSuggestion[], expert: boolean): { snapshot: Snapshot; report: ApplyBatchReport } {
    // Atomic apply: compute next nodes/edges snapshot first, then push once (undo-friendly).
    let nextNodes: Node<OpNodeData>[] = nodes.slice();
    let nextEdges: Edge<EdgeData>[] = edges.slice();
    const usedIds = new Set(nextNodes.map((n) => n.id));

    const allocNodeId = (prefix: string = 'n') => {
      let id = `${prefix}_${Math.random().toString(16).slice(2, 10)}`;
      while (usedIds.has(id)) id = `${prefix}_${Math.random().toString(16).slice(2, 10)}`;
      usedIds.add(id);
      return id;
    };

    const edgeExists = (sid: string, tid: string) => nextEdges.some((e) => e.source === sid && e.target === tid);

    const parseParams = (txt: string): any | null => {
      const parsed = safeJsonParse<any>(txt || '{}');
      return parsed.ok ? parsed.value || {} : null;
    };

    const setParams = (node: Node<OpNodeData>, obj: any): Node<OpNodeData> => ({
      ...node,
      data: { ...node.data, paramsText: JSON.stringify(obj ?? {}, null, 2) },
    });

    const ensureObj = (p: any) => (p && typeof p === 'object' ? p : {});

    const updateNodeParamsIn = (nodeId: string, fn: (p: any) => any) => {
      nextNodes = nextNodes.map((n) => {
        if (n.id !== nodeId) return n;
        const p0 = parseParams(n.data.paramsText || '{}');
        if (p0 === null) return n;
        const p1 = fn(p0);
        return setParams(n, p1);
      });
    };

    const ensureOutMappingIn = (nodeId: string, key: string, destPath: string) => {
      updateNodeParamsIn(nodeId, (p0) => {
        const p = ensureObj(p0);
        const out = ensureObj((p as any).out);
        if ((out as any)[key]) return p;
        (out as any)[key] = destPath;
        return { ...p, out };
      });
    };

    const ensureParamIn = (nodeId: string, field: string, value: any) => {
      updateNodeParamsIn(nodeId, (p0) => {
        const p = ensureObj(p0);
        const cur = (p as any)[field];
        if (cur !== undefined && cur !== null && String(cur).trim() !== '') return p;
        return { ...p, [field]: value };
      });
    };

    const ensureToolArgIn = (nodeId: string, argKey: string, value: any) => {
      updateNodeParamsIn(nodeId, (p0) => {
        const p = ensureObj(p0);
        const args = ensureObj((p as any).args);
        const cur = (args as any)[argKey];
        if (cur !== undefined && cur !== null && String(cur).trim() !== '') return p;
        (args as any)[argKey] = value;
        return { ...p, args };
      });
    };

    const autoWireResolvedIn = (sourceId: string, sourceOp: string, targetId: string, targetOp: string, srcPort: string, dstPort: string) => {
      let srcKey = mainProducedKey(sourceOp);
      if (srcPort === 'out.result') srcKey = 'result';
      else if (srcPort && srcPort.startsWith('out.')) srcKey = srcPort.slice(4);
      else if (srcPort === 'out') srcKey = mainProducedKey(sourceOp);

      const srcVar = `vars.${sourceId}.${srcKey}`;

      if (targetOp === 'output.text') {
        ensureOutMappingIn(sourceId, srcKey, 'output.text');
        return;
      }
      if (targetOp === 'output.json') {
        ensureOutMappingIn(sourceId, srcKey, 'output.json');
        return;
      }
      ensureOutMappingIn(sourceId, srcKey, srcVar);

      const refDollar = `$${srcVar}`;
      const refPath = srcVar;

      if (targetOp === 'llm.prompt') {
        ensureParamIn(targetId, 'from_env', refPath);
        return;
      }
      if (targetOp === 'llm.chat') {
        ensureParamIn(targetId, 'user_prompt', refDollar);
        return;
      }
      if (targetOp === 'memory.search' || targetOp === 'memory.embed_search' || targetOp === 'memory.hybrid_search') {
        ensureParamIn(targetId, 'query', refDollar);
        return;
      }
      if (targetOp === 'memory.add' || targetOp === 'memory.embed_add') {
        ensureParamIn(targetId, 'text', refDollar);
        return;
      }
      if (targetOp === 'prompt.save') {
        ensureParamIn(targetId, 'from_env', refPath);
        return;
      }
      if (targetOp === 'prompt.edit') {
        ensureParamIn(targetId, 'from_env', refPath);
        return;
      }
      if (targetOp === 'prompt.compose') {
        updateNodeParamsIn(targetId, (p0) => {
          const p = ensureObj(p0);
          const parts = Array.isArray((p as any).parts) ? (p as any).parts.slice() : [];
          const already = parts.some((it: any) => it && typeof it === 'object' && String(it.env || '') === refPath);
          if (already) return p;
          parts.push({ env: refPath });
          return { ...p, parts };
        });
        return;
      }
      if (targetOp === 'guards.json_parse') {
        ensureParamIn(targetId, 'source', refPath);
        return;
      }
      if (targetOp === 'tools.call') {
        ensureToolArgIn(targetId, 'prompt', refDollar);
        return;
      }
      if (targetOp === 'transduce.to_text' || targetOp === 'transduce.parse_json') {
        if (srcPort && srcPort !== 'out') ensureParamIn(targetId, 'input', srcPort);
        return;
      }
    };

    const makeEdge = (sid: string, tid: string, sp: string, dp: string): Edge<EdgeData> => {
      const auto = expert && (uiPrefs.dev?.autoPortContract ?? true) ? suggestedPortContract(sid, tid, sp, dp) : null;
      return {
        id: `e${sid}-${tid}-${Math.random().toString(16).slice(2)}`,
        source: sid,
        target: tid,
        sourceHandle: sp || undefined,
        targetHandle: dp || undefined,
        data: { whenText: '', gateText: auto?.gateText ?? '', srcPort: sp, dstPort: dp },
      };
    };

    const report: ApplyBatchReport = { applied: 0, skipped: 0, nodesAdded: 0, edgesAdded: 0, gatesAdded: 0 };

    for (const sug of sugs) {
      const srcNode = nextNodes.find((n) => n.id === sug.src);
      const dstNode = nextNodes.find((n) => n.id === sug.dst);
      if (!srcNode || !dstNode) {
        report.skipped++;
        continue;
      }

      if (!sug.chain.length) {
        if (edgeExists(sug.src, sug.dst)) {
          report.skipped++;
          continue;
        }
        const e = makeEdge(sug.src, sug.dst, sug.srcPort || 'out', sug.dstPort || 'in');
        nextEdges = addEdge(e, nextEdges);
        report.edgesAdded += 1;
        if ((e.data as any)?.gateText) report.gatesAdded += 1;
        if (uiPrefs.dev?.autoWire ?? true) autoWireResolvedIn(sug.src, srcNode.data.op, sug.dst, dstNode.data.op, sug.srcPort || 'out', sug.dstPort || 'in');
        report.applied++;
        continue;
      }

      // Insert chain of transducers
      const chain = sug.chain;
      const mids: string[] = [];
      const sx = srcNode.position.x,
        sy = srcNode.position.y;
      const tx = dstNode.position.x,
        ty = dstNode.position.y;

      for (let i = 0; i < chain.length; i++) {
        const opName = chain[i];
        const mid = allocNodeId('n');
        mids.push(mid);
        const frac = (i + 1) / (chain.length + 1);
        const pos = { x: sx + (tx - sx) * frac + 24, y: sy + (ty - sy) * frac + 24 };
        const meta = opMeta(opName);
        const cat = meta ? suggestCategory(meta) : 'Other';
        const st = styleForCategory(cat);
        let paramsText = paramsTemplateForOp(opName);
        // Best-effort: set input channel for first transducer.
        if (i === 0 && (opName === 'transduce.to_text' || opName === 'transduce.parse_json')) {
          const parsed = safeJsonParse<any>(paramsText || '{}');
          if (parsed.ok) {
            const obj = parsed.value || {};
            if (!obj.input && sug.srcPort && sug.srcPort !== 'out') obj.input = sug.srcPort;
            paramsText = JSON.stringify(obj, null, 2);
          }
        }
        nextNodes = nextNodes.concat([
          {
            id: mid,
            position: pos,
            type: 'opNode',
            data: {
              op: opName,
              label: meta?.ui?.label ?? opName,
              category: cat,
              color: st.color,
              borderStyle: st.borderStyle,
              paramsText,
            },
          },
        ]);
        report.nodesAdded += 1;
      }

      const edgesToAdd: Edge<EdgeData>[] = [];
      edgesToAdd.push(makeEdge(sug.src, mids[0], sug.srcPort || 'out', 'in'));
      for (let i = 0; i < mids.length - 1; i++) edgesToAdd.push(makeEdge(mids[i], mids[i + 1], 'out', 'in'));
      edgesToAdd.push(makeEdge(mids[mids.length - 1], sug.dst, 'out', sug.dstPort || 'in'));

      for (const e of edgesToAdd) {
        nextEdges = addEdge(e, nextEdges);
        report.edgesAdded += 1;
        if ((e.data as any)?.gateText) report.gatesAdded += 1;
      }

      if (uiPrefs.dev?.autoWire ?? true) {
        autoWireResolvedIn(sug.src, srcNode.data.op, mids[0], chain[0], sug.srcPort || 'out', 'in');
        for (let i = 0; i < mids.length - 1; i++) autoWireResolvedIn(mids[i], chain[i], mids[i + 1], chain[i + 1], 'out', 'in');
        autoWireResolvedIn(mids[mids.length - 1], chain[chain.length - 1], sug.dst, dstNode.data.op, 'out', sug.dstPort || 'in');
      }

      report.applied++;
    }

	    return { snapshot: { nodes: nextNodes, edges: nextEdges, entry, uiPrefs, blocks }, report };
  }

  function applyEdgeSuggestion(s: EdgeSuggestion, expert: boolean = true) {
    const { snapshot, report } = applyEdgeSuggestionsBatch([s], expert);
    if (!report.applied) {
      setStatus('Suggestion ignorée (déjà appliquée ou invalide)');
      return;
    }
    hist.push(snapshot);
    const msg = expert
      ? `Suggestion appliquée (expert): +${report.nodesAdded} nodes, +${report.edgesAdded} edges, +${report.gatesAdded} gates (Undo disponible)`
      : `Suggestion appliquée (normal): +${report.nodesAdded} nodes, +${report.edgesAdded} edges (sans gates) (Undo disponible)`;
    setStatus(msg);
  }


  function paramsTemplateForOp(opName: string): string {
    const op = opMeta(opName);
    const schema = op?.spec?.inputs_schema;
    if (!schema) return "{}";
    const tpl: any = templateFromJsonSchema(schema, { includeOptional: true }) ?? {};

    // Prefill essentials from project defaults (UI convenience).
    const defProf = uiPrefs.project?.llm?.default || 'main';
    const prof = uiPrefs.project?.llm?.profiles?.[defProf];
    if (opName === 'llm.chat' || opName === 'llm.prompt') {
      if (!tpl.profile) tpl.profile = defProf;
      if (prof) {
        if (tpl.temperature === undefined && prof.temperature !== undefined) tpl.temperature = prof.temperature;
        if (tpl.max_tokens === undefined && prof.max_output_tokens !== undefined) tpl.max_tokens = prof.max_output_tokens;
      }
      if (tpl.json_mode === undefined) tpl.json_mode = (prof && (prof as any).json_mode_default !== undefined) ? Boolean((prof as any).json_mode_default) : false;
      if (opName === 'llm.chat' && (tpl.system === undefined || tpl.system === null || String(tpl.system).trim() === '') && prof && (prof as any).system) {
        tpl.system = String((prof as any).system);
      }
    }
    if (opName === 'tools.call') {
      const profs = uiPrefs.project?.tools?.profiles;
      if (profs && typeof profs === 'object') {
        const keys = Object.keys(profs);
        if (keys.length === 1 && !tpl.profile) tpl.profile = keys[0];
      }
    }

    return JSON.stringify(tpl ?? {}, null, 2);
  }

  function addOpNode(opName: string) {
    const meta = opMeta(opName);
    const cat = meta ? suggestCategory(meta) : "Other";
    const st = styleForCategory(cat);
    const id = normalizeId("n");
    const pos = rf.current?.project({ x: 140, y: 120 }) ?? { x: 140, y: 120 };
    const newNode: Node<OpNodeData> = {
      id,
      position: pos,
      type: "opNode",
      data: {
        op: opName,
        label: meta?.ui?.label ?? opName,
        category: cat,
        color: st.color,
        borderStyle: st.borderStyle,
        paramsText: paramsTemplateForOp(opName),
      },
    };
    setNodes((nds) => nds.concat(newNode));
    if (!nodes.length) setEntry(id);
    setStatus(`Node ajouté: ${opName}`);
  }

  function onConnect(conn: Connection) {
    // Fold nodes are view-only (Simple mode). Switch to Expert to edit structural wiring.
    if ((conn.source || '').startsWith('fold.') || (conn.target || '').startsWith('fold.')) {
      setStatus('Connexion ignorée: ce bloc est un "fold" (structurel, view-only). Passe en mode Expert pour éditer le wiring kernel.*.');
      return;
    }
    const srcPort = (conn.sourceHandle as string | null) ?? "out";
    const dstPort = (conn.targetHandle as string | null) ?? "in";
    const auto = (uiPrefs.dev?.autoPortContract ?? true) ? suggestedPortContract(conn.source!, conn.target!, srcPort, dstPort) : null;

    // If schemas don't match, suggest a transducer chain (best-effort).
    if (!auto && (uiPrefs.dev?.suggestTransducers ?? true)) {
      const chain = findTransducerChain(conn.source!, conn.target!, srcPort, dstPort, 2);
      const tname = (chain && chain.length === 1) ? chain[0] : null;
      const tchain = (chain && chain.length) ? chain : null;
      if (tchain && tchain.length > 1) {
        const ok = window.confirm(`Aucun contrat direct trouvé. Insérer une chaîne de transducers (${tchain.join(' → ')}) entre les deux nodes ?`);
        if (ok) {
          applyEdgeSuggestion({
            id: 'tmp',
            src: conn.source!,
            dst: conn.target!,
            srcPort,
            dstPort,
            chain: tchain,
            score: 0,
            direct: false,
            srcCat: String(nodes.find((n) => n.id === conn.source!)?.data.category || 'Other'),
            dstCat: String(nodes.find((n) => n.id === conn.target!)?.data.category || 'Other'),
            overlapSchemas: [],
            explain: `Via transducers: ${tchain.join(' → ')}`,
          });
          return;
        }
      }

      if (tname) {
        const ok = window.confirm(`Aucun contrat direct trouvé. Insérer un transducer '${tname}' entre les deux nodes ?`);
        if (ok) {
          const sid = conn.source!;
          const tid = conn.target!;
          const sNode = nodes.find((n) => n.id === sid);
          const tNode = nodes.find((n) => n.id === tid);
          const mid = normalizeId("n");
          const pos = sNode && tNode ? { x: (sNode.position.x + tNode.position.x) / 2 + 20, y: (sNode.position.y + tNode.position.y) / 2 + 20 } : { x: 220, y: 140 };
          const meta = opMeta(tname);
          const cat = meta ? suggestCategory(meta) : "Other";
          const st = styleForCategory(cat);
          const newNode: Node<OpNodeData> = {
            id: mid,
            position: pos,
            type: "opNode",
            data: {
              op: tname,
              label: meta?.ui?.label ?? tname,
              category: cat,
              color: st.color,
              borderStyle: st.borderStyle,
              paramsText: paramsTemplateForOp(tname),
            },
          };

          setNodes((nds) => nds.concat(newNode));

          // Edge A: source -> transducer
          const aAuto = (uiPrefs.dev?.autoPortContract ?? true) ? suggestedPortContract(sid, mid, srcPort, "in") : null;
          const e1: Edge<EdgeData> = {
            id: `e${sid}-${mid}-${Math.random().toString(16).slice(2)}`,
            source: sid,
            target: mid,
            sourceHandle: srcPort || undefined,
            targetHandle: "in",
            data: { whenText: "", gateText: aAuto?.gateText ?? "", srcPort: srcPort, dstPort: "in" },
          };

          // Edge B: transducer -> target
          const bAuto = (uiPrefs.dev?.autoPortContract ?? true) ? suggestedPortContract(mid, tid, "out", dstPort) : null;
          const e2: Edge<EdgeData> = {
            id: `e${mid}-${tid}-${Math.random().toString(16).slice(2)}`,
            source: mid,
            target: tid,
            sourceHandle: "out",
            targetHandle: dstPort || undefined,
            data: { whenText: "", gateText: bAuto?.gateText ?? "", srcPort: "out", dstPort: dstPort },
          };

          setEdges((eds) => addEdge(e2, addEdge(e1, eds)));
          setStatus(`Transducer inséré: ${tname}`);

          // Note: auto-wire is best-effort and relies on nodes being present in state.
          // The inserted node will be wired on the next user interaction/edit.
          return;
        }
      }
    }

    const e: Edge<EdgeData> = {
      id: `e${conn.source}-${conn.target}-${Math.random().toString(16).slice(2)}`,
      source: conn.source!,
      target: conn.target!,
      sourceHandle: srcPort || undefined,
      targetHandle: dstPort || undefined,
      data: {
        whenText: "",
        gateText: auto?.gateText ?? "",
        srcPort: auto?.srcPort ?? srcPort ?? "",
        dstPort: auto?.dstPort ?? dstPort ?? "",
      },
    };
    setEdges((eds) => addEdge(e, eds));
    if (auto) setStatus("Edge ajouté + gate port_contract (auto)");
    if (uiPrefs.dev?.autoWire ?? true) autoWireAfterConnect(conn.source!, conn.target!, srcPort, dstPort);
  }

  async function loadEventsFile(file: File | null) {
    if (!file) return;
    const txt = await readTextFile(file);

    // Accept either NDJSON (1 json / line) or a JSON array.
    const events: any[] = [];
    const tryWhole = safeJsonParse<any>(txt);
    if (tryWhole.ok && Array.isArray(tryWhole.value)) {
      events.push(...tryWhole.value);
    } else {
      const lines = txt.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
      for (const line of lines) {
        const parsed = safeJsonParse<any>(line);
        if (parsed.ok) events.push(parsed.value);
      }
    }

    setRunEvents(dedupeEdgeEvents(events));
    setRunIndex(0);
    setRunPlaying(false);
    setStatus(`Events chargés: ${file.name} (${events.length})`);
  }

  async function loadGraphFiles(files: FileList | null) {
    if (!files || !files.length) return;
    const fs = Array.from(files);
    const graphFile = fs.find((f) => f.name.endsWith(".json") && f.name.includes("graph")) ?? fs[0];
    const txt = await readTextFile(graphFile);
    const parsed = safeJsonParse<WireGraph>(txt);
    if (!parsed.ok) {
      setStatus(`Graph JSON invalide: ${parsed.error}`);
      return;
    }
    let layout: Layout | undefined;
    const layoutFile = fs.find((f) => f.name.endsWith("layout.json") || f.name.endsWith(".layout.json"));
    if (layoutFile) {
      const ltxt = await readTextFile(layoutFile);
      const lparsed = safeJsonParse<Layout>(ltxt);
      if (lparsed.ok) layout = lparsed.value;
    }
    const prefsFile = fs.find((f) => f.name.endsWith("ui_prefs.json") || f.name.endsWith(".prefs.json"));
    let prefs: UiPrefs | undefined;
    if (prefsFile) {
      const ptxt = await readTextFile(prefsFile);
      const pparsed = safeJsonParse<UiPrefs>(ptxt);
      if (pparsed.ok) prefs = pparsed.value;
    }
    const blocksFile = fs.find((f) => f.name.endsWith("blocks.json") || f.name.endsWith(".blocks.json"));
    let blocksObj: any = undefined;
    if (blocksFile) {
      const btxt = await readTextFile(blocksFile);
      const bparsed = safeJsonParse<any>(btxt);
      if (bparsed.ok) blocksObj = bparsed.value;
    }
    const nextPrefs = prefs ?? uiPrefs;
    const applied = applyWireToUI(parsed.value, layout, catalog, nextPrefs, (blocksObj && typeof blocksObj === "object") ? blocksObj : (blocks || {}));
    applyingHistoryRef.current = true;
    setUiPrefs(nextPrefs);
    setBlocks((blocksObj && typeof blocksObj === "object") ? blocksObj : (blocks || {}));
    setNodes(applied.nodes);
    setEdges(applied.edges);
    setEntry(applied.entry);
    setSelectedNode(null);
    setSelectedEdge(null);
    window.setTimeout(() => (applyingHistoryRef.current = false), 0);
    hist.reset({ nodes: applied.nodes, edges: applied.edges, entry: applied.entry, uiPrefs: nextPrefs, blocks: (blocksObj && typeof blocksObj === "object") ? blocksObj : (blocks || {}) });
    setStatus(`Graph chargé: ${graphFile.name}${layoutFile ? " (+layout)" : ""}${prefsFile ? " (+prefs)" : ""}${blocksFile ? " (+blocks)" : ""}`);
  }

  const applyCatalog = useCallback(
    (next: UiCatalog, label: string) => {
      setCatalog(next);
      const cats = new Set((next.ops || []).map((o) => suggestCategory(o)));
      setUiPrefs((p) => {
        const cs = { ...p.categoryStyles };
        for (const c of cats) {
          if (!cs[c]) {
            const fromOp = (next.ops || []).find((o) => suggestCategory(o) === c)?.ui?.color;
            cs[c] = { color: fromOp || "#111827", borderStyle: "solid" };
          }
        }
        return { ...p, categoryStyles: cs };
      });
      setStatus(`Catalog chargé: ${label}`);
    },
    [setCatalog, setUiPrefs]
  );

  // Auto-load a default UI catalog (best-effort)
  useEffect(() => {
    if (catalog) return;
    let cancelled = false;
    (async () => {
      try {
        // Prefer live project catalog if the backend exposes it.
        // Works with `blockbus up` (UI + API same origin).
        try {
          const r2 = await fetch('/api/dev/catalog');
          if (r2.ok) {
            const j = await r2.json();
            if (!cancelled && j && j.ok && j.catalog && Array.isArray(j.catalog.ops)) {
              applyCatalog(j.catalog as any, 'api/dev/catalog');
              // Apply project defaults (profiles/tools) to UI prefs (no secrets).
              const pd = j.project_defaults || j.project;
              if (pd && typeof pd === 'object') {
                setUiPrefs((p) => {
                  const next: UiPrefs = { ...p, project: { ...p.project } };
                  const llm = (pd as any).llm;
                  if (llm && typeof llm === 'object') {
                    const def = String(llm.default_profile || llm.default || next.project.llm.default || 'main');
                    next.project.llm.default = def;
                    const profs = (llm.profiles && typeof llm.profiles === 'object') ? llm.profiles : {};
                    const outProfs: any = {};
                    for (const [k, v] of Object.entries(profs)) {
                      const vv: any = v as any;
                      outProfs[String(k)] = {
                        name: String(k),
                        provider: String(vv.provider || 'none'),
                        model: String(vv.model || ''),
                        base_url: vv.base_url ? String(vv.base_url) : undefined,
                        api_key_env: vv.api_key_env ? String(vv.api_key_env) : undefined,
                        temperature: (vv.temperature !== undefined) ? Number(vv.temperature) : undefined,
                        max_output_tokens: (vv.max_output_tokens !== undefined) ? Number(vv.max_output_tokens) : undefined,
                        system: (vv.system !== undefined) ? String(vv.system) : undefined,
                        json_mode_default: (vv.json_mode_default !== undefined) ? Boolean(vv.json_mode_default) : undefined,
                      };
                    }
                    next.project.llm.profiles = outProfs;
                  }
                  const tools = (pd as any).tools;
                  if (tools && typeof tools === 'object') {
                    const profs = (tools as any).profiles;
                    if (profs && typeof profs === 'object') {
                      const out: any = {};
                      for (const [k, v] of Object.entries(profs)) {
                        const vv: any = v as any;
                        out[String(k)] = { name: String(k), tool: String(vv.tool || ''), state: vv.state && typeof vv.state === 'object' ? vv.state : {} };
                      }
                      next.project.tools = { profiles: out };
                    }
                  }
                  return next;
                });
              }
              return;
            }
          }
        } catch {
          // ignore
        }

        const res = await fetch('/ui_catalog.default.json');
        if (!res.ok) return;
        const obj = await res.json();
        if (cancelled) return;
        if (obj && Array.isArray(obj.ops)) {
          applyCatalog(obj as any, 'ui_catalog.default.json');
        }
      } catch {
        // ignore
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [catalog, applyCatalog]);

  // Auto-load packs when visiting the Packs view (best-effort).
  useEffect(() => {
    if (view !== 'packs') return;
    if (packsLoading) return;
    if (packs && Array.isArray(packs)) return;
    loadPacksNow();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [view]);

  async function loadCatalogFile(file: File | null) {
    if (!file) return;
    const txt = await readTextFile(file);
    const parsed = safeJsonParse<UiCatalog>(txt);
    if (!parsed.ok) {
      setStatus(`Catalog JSON invalide: ${parsed.error}`);
      return;
    }
    applyCatalog(parsed.value, file.name);
  }

  function saveGraph() {
    const graph = toWireGraph(nodes, edges, entry);
    downloadText("graph.json", JSON.stringify(graph, null, 2));
    setStatus("graph.json exporté");
  }

  function saveWorkspace() {
    const graph = toWireGraph(nodes, edges, entry);
    const layout = buildLayout(nodes);
    downloadText("graph.json", JSON.stringify(graph, null, 2));
    downloadText("layout.json", JSON.stringify(layout, null, 2));
    downloadText("ui_prefs.json", JSON.stringify(uiPrefs, null, 2));
    downloadText("blocks.json", JSON.stringify(blocks ?? {}, null, 2));
    setStatus("workspace exporté (graph+layout+ui_prefs+blocks)");
  }

  function showRunCommand() {
    const runId = nowRunId();
    const cmd = [
      "# Run from your BlockBus project root (where blockbus.toml is)",
      "# 1) Export graph.json from the UI and place it next to blockbus.toml",
      "# 2) Run:",
      `blockbus graph run --path . --graph graph.json --export --run-id ${runId}`,
      "# Artifacts:",
      `# - runs/${runId}/events.ndjson`,
      `# - runs/${runId}/graph.json`,
      `# - runs/${runId}/state.json`,
      "",
    ].join("\n");
    downloadText("run_command.txt", cmd);
    setStatus(`Commande d'exécution exportée (run_command.txt) — run_id=${runId}`);
  }

  async function devRunNow() {
    const baseRaw = (uiPrefs.dev?.apiBaseUrl || "").trim();
    const base = (baseRaw ? baseRaw.replace(/\/+$/, "") : window.location.origin);
    if (!base) {
      setStatus("Dev run: dev.apiBaseUrl est vide");
      return;
    }
    if (!devArmed) {
      setStatus("Dev run: coche la case DEV avant d'exécuter");
      return;
    }
    const runId = nowRunId();
    const graph = toWireGraph(nodes, edges, entry);

    setDevRunning(true);
    setDevLastOutput("");
    setDevLastOutputJson(null);
    setDevLastState(null);
    setDevLastIssues([]);
    try {
      const res = await fetch(`${base}/api/dev/run`, {
        method: "POST",
        headers: {
          "content-type": "application/json",
          "x-blockbus-dev-run": "1",
        },
        body: JSON.stringify({ graph, blocks, input_text: devInputText, export: devExportArtifacts, run_id: runId }),
      });
      const data = await res.json().catch(() => null);
      if (!res.ok || !data || !data.ok) {
        const issues = Array.isArray((data as any)?.issues) ? (data as any).issues : [];
        setDevLastIssues(issues);
        const hint = issues.length ? ` (issues=${issues.length})` : "";
        setStatus(`Dev run error: ${data?.error || res.statusText}${hint}`);
        return;
      }
      const events = Array.isArray(data.events) ? data.events : [];
      setRunEvents(dedupeEdgeEvents(events));
      setRunIndex(0);
      setRunPlaying(false);
      setStatus(`Dev run OK — run_id=${data.run_id} events=${events.length}`);
      setDevLastState((data as any).state ?? null);
      setDevLastOutput(String((data as any).output ?? ""));
      setDevLastOutputJson((data as any).output_json ?? ((data as any).state?.output?.json ?? null));
      setDevLastIssues(Array.isArray((data as any).issues) ? (data as any).issues : []);
      if (data.output) {
        // keep a visible hint in status
        setStatus((s) => s + `\noutput: ${String(data.output).slice(0, 240)}`);
      }
    } catch (e: any) {
      setStatus(`Dev run failed: ${e?.message || String(e)}`);
    } finally {
      setDevRunning(false);
    }
  }

  function apiBaseUrl(): string {
    const baseRaw = (uiPrefs.dev?.apiBaseUrl || "").trim();
    const base = baseRaw ? baseRaw.replace(/\/+$/, "") : window.location.origin;
    return base || window.location.origin;
  }

  async function loadPacksNow() {
    const base = apiBaseUrl();
    setPacksLoading(true);
    try {
      const res = await fetch(`${base}/api/dev/packs`, { method: 'GET' });
      const data = await res.json().catch(() => null);
      if (!res.ok || !data || !data.ok) {
        setStatus(`Packs: ${data?.error || res.statusText}`);
        setPacks(null);
        return;
      }
      setPacks(Array.isArray(data.packs) ? data.packs : []);
      setStatus(`Packs chargés: ${(data.packs || []).length}`);
    } catch (e: any) {
      setStatus(`Packs load failed: ${e?.message || String(e)}`);
      setPacks(null);
    } finally {
      setPacksLoading(false);
    }
  }

  async function loadBlocksFromProjectNow() {
    const base = apiBaseUrl();
    try {
      const res = await fetch(`${base}/api/dev/blocks`, { method: 'GET' });
      const data = await res.json().catch(() => null);
      if (!res.ok || !data || !data.ok) {
        setStatus(`Blocks (project) error: ${data?.error || res.statusText}`);
        return;
      }
      const obj = (data.blocks && typeof data.blocks === 'object') ? data.blocks : {};
      setBlocks(obj);
      setStatus(`Blocks chargés depuis le projet (${Object.keys(obj).length})`);
    } catch (e: any) {
      setStatus(`Blocks load failed: ${e?.message || String(e)}`);
    }
  }

  async function saveBlocksToProjectNow() {
    const base = apiBaseUrl();
    if (!devWriteArmed) {
      setStatus('Write désarmé. Coche “WRITE” avant de sauvegarder dans le projet.');
      return;
    }
    try {
      const res = await fetch(`${base}/api/dev/blocks`, {
        method: 'POST',
        headers: { 'content-type': 'application/json', 'x-blockbus-dev-write': '1' },
        body: JSON.stringify({ blocks }),
      });
      const data = await res.json().catch(() => null);
      if (!res.ok || !data || !data.ok) {
        setStatus(`Blocks save error: ${data?.error || res.statusText}`);
        return;
      }
      setStatus(`Blocks sauvegardés dans le projet: ${String(data.written || '')}`);
    } catch (e: any) {
      setStatus(`Blocks save failed: ${e?.message || String(e)}`);
    }
  }


function studioInsertExtract(asUri: 'data.text/v1' | 'data.json/v1') {
  if (!studioPicked) {
    setStatus('Outputs Studio: sélectionne un champ dans JSON (click-to-extract) d’abord.');
    return;
  }
  const srcId = studioPicked.sourceNodeId;
  if (!srcId) {
    setStatus('Outputs Studio: node source introuvable (event sans node_id).');
    return;
  }
  const srcNode = nodes.find((n) => n.id === srcId);
  if (!srcNode) {
    setStatus(`Outputs Studio: node source absent dans le graph: ${srcId}`);
    return;
  }

  const outputOp = asUri === 'data.json/v1' ? 'output.json' : 'output.text';
  const existingOut = nodes.find((n) => n.data?.op === outputOp);
  const expert = (uiPrefs.editor?.nodeMode || 'simple') === 'expert';

  // Atomic apply (undo-friendly)
  const snapshot: Snapshot = { nodes, edges, entry, uiPrefs, blocks };
  let nextNodes: Node<OpNodeData>[] = nodes.slice();
  let nextEdges: Edge<EdgeData>[] = edges.slice();
  const used = new Set(nextNodes.map((n) => n.id));
  const alloc = (prefix: string = 'n') => {
    let id = `${prefix}_${Math.random().toString(16).slice(2, 10)}`;
    while (used.has(id)) id = `${prefix}_${Math.random().toString(16).slice(2, 10)}`;
    used.add(id);
    return id;
  };

  const makeNode = (opName: string, pos: { x: number; y: number }, paramsObj: any = null): Node<OpNodeData> => {
    const meta = opMeta(opName);
    const cat = meta ? suggestCategory(meta) : 'Other';
    const st = styleForCategory(cat);
    let paramsText = paramsTemplateForOp(opName);
    if (paramsObj && typeof paramsObj === 'object') paramsText = JSON.stringify(paramsObj, null, 2);
    return {
      id: alloc('n'),
      position: pos,
      type: 'opNode',
      data: {
        op: opName,
        label: meta?.ui?.label ?? opName,
        category: cat,
        color: st.color,
        borderStyle: st.borderStyle,
        paramsText,
      },
    };
  };

  const makeEdgeWithAutoGate = (sid: string, tid: string, sp: string, dp: string): Edge<EdgeData> => {
    const auto = expert && (uiPrefs.dev?.autoPortContract ?? true) ? suggestedPortContract(sid, tid, sp, dp) : null;
    return {
      id: `e${sid}-${tid}-${Math.random().toString(16).slice(2)}`,
      source: sid,
      target: tid,
      sourceHandle: sp || undefined,
      targetHandle: dp || undefined,
      data: { whenText: '', gateText: auto?.gateText ?? '', srcPort: sp, dstPort: dp },
    };
  };

  const sx = srcNode.position.x, sy = srcNode.position.y;
  let outId = existingOut?.id || '';
  if (!outId) {
    const outPos = { x: sx + 420, y: sy + 40 };
    const outNode = makeNode(outputOp, outPos, null);
    outId = outNode.id;
    nextNodes = nextNodes.concat([outNode]);
    if (!nodes.length) {
      // nothing
    }
  }

  // Insert transduce.extract between source and output
  const midPos = { x: sx + 210, y: sy + 20 };
  const tpl = safeJsonParse<any>(paramsTemplateForOp('transduce.extract') || '{}');
  const p0 = tpl.ok ? (tpl.value || {}) : {};
  p0.path = studioPicked.path || '';
  p0.as = asUri;
  if (!p0.input) p0.input = 'out';
  const midNode = makeNode('transduce.extract', midPos, p0);
  nextNodes = nextNodes.concat([midNode]);

  // Ensure no duplicate edges in the exact same direction (best-effort)
  const edgeExists = (a: string, b: string) => nextEdges.some((e) => e.source === a && e.target === b);
  const e1 = makeEdgeWithAutoGate(srcId, midNode.id, 'out', 'in');
  const e2 = makeEdgeWithAutoGate(midNode.id, outId, 'out', 'in');
  if (!edgeExists(e1.source, e1.target)) nextEdges = addEdge(e1, nextEdges);
  if (!edgeExists(e2.source, e2.target)) nextEdges = addEdge(e2, nextEdges);

  hist.push(snapshot);
  setNodes(nextNodes);
  setEdges(nextEdges);
  if (!entry || entry === 'n0') setEntry(srcId);

  const pretty = `${outputOp} ← transduce.extract(path=${studioPicked.path || '(root)'}, as=${asUri})`;
  setStatus(`Inserted: ${pretty} (Undo disponible)`);
}

  function validateParams() {
    const bad: string[] = [];
    for (const n of nodes) {
      const parsed = safeJsonParse<any>(n.data.paramsText || "{}");
      if (!parsed.ok) bad.push(`Node ${n.id} params JSON invalide: ${parsed.error}`);
    }
    for (const e of edges) {
      const d = e.data as EdgeData | undefined;
      if (d?.gateText) {
        const parsed = safeJsonParse<any>(d.gateText);
        if (!parsed.ok) bad.push(`Edge ${e.id} gate JSON invalide (sera traité comme string): ${parsed.error}`);
      }
    }
    setStatus(bad.length ? bad.join("\n") : "Validation OK (JSON parsable)");
  }

  function resetWorkflow(all: boolean) {
    const ok = window.confirm(all ? "Réinitialiser workflow + paramètres UI/projet ?" : "Réinitialiser le workflow (graph) ?");
    if (!ok) return;
    applyingHistoryRef.current = true;
    setNodes([]);
    setEdges([]);
    setEntry("n0");
    if (all) setUiPrefs(defaultUiPrefs());
    setSelectedNode(null);
    setSelectedEdge(null);
    window.setTimeout(() => (applyingHistoryRef.current = false), 0);
    if (all) setBlocks({});
    hist.reset({ nodes: [], edges: [], entry: "n0", uiPrefs: all ? defaultUiPrefs() : uiPrefs, blocks: all ? {} : (blocks || {}) });
    setStatus(all ? "Tout réinitialisé" : "Workflow réinitialisé");
  }


function portsForBlock(name: string): { inPorts: string[]; outPorts: string[] } {
  const bd: any = (blocks as any)?.[name];
  const ins = bd?.io?.inputs;
  const outs = bd?.io?.outputs;
  const inPorts: string[] = [];
  const outPorts: string[] = [];
  if (Array.isArray(ins)) for (const it of ins) if (it && (it as any).name) inPorts.push(String((it as any).name));
  if (Array.isArray(outs)) for (const ot of outs) if (ot && (ot as any).name) outPorts.push(String((ot as any).name));
  if (!inPorts.length) inPorts.push('in');
  if (!outPorts.length) outPorts.push('out');
  return { inPorts, outPorts };
}

function addBlockUseNode(name: string) {
  const meta = opMeta('block.use');
  const cat = 'Blocks';
  const st = styleForCategory(cat);
  const id = normalizeId('b');
  const pos = rf.current?.project({ x: 160, y: 140 }) ?? { x: 160, y: 140 };
  const ports = portsForBlock(name);
  const newNode: Node<OpNodeData> = {
    id,
    position: pos,
    type: 'opNode',
    data: {
      op: 'block.use',
      label: `Block: ${name}`,
      category: cat,
      color: st.color,
      borderStyle: st.borderStyle,
      paramsText: JSON.stringify({ name }, null, 2),
      __inPorts: ports.inPorts,
      __outPorts: ports.outPorts,
    },
  };
  setNodes((nds) => nds.concat(newNode));
  if (!nodes.length) setEntry(id);
  setStatus(`Block ajouté: ${name}`);
}

function expandBlockUseInline(nodeId: string) {
  if (!catalog) {
    setStatus('Expand block: charge un ui_catalog.json (pour styles/labels).');
    return;
  }
  const bn = nodes.find((n) => n.id === nodeId);
  if (!bn || bn.data.op !== 'block.use') {
    setStatus('Expand block: sélectionne un node block.use');
    return;
  }
  const parsed = safeJsonParse<any>(bn.data.paramsText || '{}');
  if (!parsed.ok) {
    setStatus('Expand block: params JSON invalide');
    return;
  }
  const name = String(parsed.value?.name || parsed.value?.block || '').trim();
  if (!name || !(blocks as any)?.[name]) {
    setStatus(`Expand block: block introuvable: ${name || '(empty)'}`);
    return;
  }
  const bd: any = (blocks as any)[name];
  const inner = bd?.graph;
  if (!inner || typeof inner !== 'object' || !Array.isArray(inner.nodes) || !Array.isArray(inner.edges)) {
    setStatus('Expand block: graph interne invalide');
    return;
  }

  const prefix = `${nodeId}__`;
  const layout = (bd?.layout && typeof bd.layout === 'object') ? bd.layout : null;
  const innerEntry = String(inner.entry || (inner.nodes[0]?.id || ''));

  // IO maps
  const io = (bd?.io && typeof bd.io === 'object') ? bd.io : { inputs: [], outputs: [] };
  const ins = Array.isArray(io.inputs) ? io.inputs : [];
  const outs = Array.isArray(io.outputs) ? io.outputs : [];
  const inMap: Record<string, any> = {};
  const outMap: Record<string, any> = {};
  for (const it of ins) if (it && it.name) inMap[String(it.name)] = it;
  for (const ot of outs) if (ot && ot.name) outMap[String(ot.name)] = ot;

  const mapId = (iid: string) => `${prefix}${iid}`;

  // Build inner UI nodes
  const addedNodes: Node<OpNodeData>[] = [];
  for (const wn of inner.nodes) {
    if (!wn || typeof wn !== 'object') continue;
    const iid = String((wn as any).id || '');
    if (!iid) continue;
    const opName = String((wn as any).op || '');
    const paramsObj = (wn as any).params && typeof (wn as any).params === 'object' ? (wn as any).params : {};
    const meta = opMeta(opName);
    const cat = meta ? suggestCategory(meta) : 'Other';
    const st = styleForCategory(cat);
    const label = meta?.ui?.label ?? opName;
    const lpos = layout?.nodes?.[iid] ?? { x: 0, y: 0 };
    const pos = { x: bn.position.x + 40 + Number(lpos.x || 0), y: bn.position.y + 40 + Number(lpos.y || 0) };
    addedNodes.push({
      id: mapId(iid),
      position: pos,
      type: 'opNode',
      data: {
        op: opName,
        label,
        category: cat,
        color: st.color,
        borderStyle: st.borderStyle,
        paramsText: JSON.stringify(paramsObj ?? {}, null, 2),
      },
    } as any);
  }

  // Build inner UI edges
  const addedEdges: Edge<EdgeData>[] = [];
  for (const we of inner.edges) {
    if (!we || typeof we !== 'object') continue;
    const src = String((we as any).src || '');
    const dst = String((we as any).dst || '');
    if (!src || !dst) continue;
    const sp = String((we as any).src_port || 'out');
    const dp = String((we as any).dst_port || 'in');
    const gate = (we as any).gate;
    const when = (we as any).when;
    addedEdges.push({
      id: `e${mapId(src)}-${mapId(dst)}-${Math.random().toString(16).slice(2)}`,
      source: mapId(src),
      target: mapId(dst),
      sourceHandle: sp,
      targetHandle: dp,
      data: {
        whenText: typeof when === 'string' ? when : '',
        gateText: gate ? (typeof gate === 'string' ? gate : JSON.stringify(gate, null, 2)) : '',
        srcPort: sp,
        dstPort: dp,
      },
    } as any);
  }

  // Rewire external edges that hit the block node
  let nextEdges: Edge<EdgeData>[] = edges.map((e) => {
    const src = e.source;
    const dst = e.target;
    const sh = (e as any).sourceHandle as string | undefined;
    const th = (e as any).targetHandle as string | undefined;
    const d = (e.data as any) || {};

    // incoming
    if (dst === nodeId) {
      const port = String(th || d.dstPort || 'in');
      const target = inMap[port] || (ins[0] || null);
      if (target && target.node) {
        const newDst = mapId(String(target.node || innerEntry));
        const newDp = String(target.port || 'in');
        return { ...e, target: newDst, targetHandle: newDp, data: { ...d, dstPort: newDp } } as any;
      }
    }
    // outgoing
    if (src === nodeId) {
      const port = String(sh || d.srcPort || 'out');
      const target = outMap[port] || (outs[0] || null);
      if (target && target.node) {
        const newSrc = mapId(String(target.node || innerEntry));
        const newSp = String(target.port || 'out');
        return { ...e, source: newSrc, sourceHandle: newSp, data: { ...d, srcPort: newSp } } as any;
      }
    }
    return e;
  });

  // Remove the block node itself
  const nextNodes = nodes.filter((n) => n.id !== nodeId).concat(addedNodes);
  nextEdges = nextEdges.filter((e) => e.source !== nodeId && e.target !== nodeId).concat(addedEdges);

  const nextEntry = (entry === nodeId) ? mapId(innerEntry) : entry;

  const snapshot: Snapshot = { nodes: nextNodes, edges: nextEdges, entry: nextEntry, uiPrefs, blocks };
  hist.push(snapshot);
  setStatus(`Block déplié inline: ${name} → +${addedNodes.length} nodes, +${addedEdges.length} edges`);
}

function createBlockFromSelection() {
  if (view !== 'workflow') {
    setStatus('Build Block: disponible uniquement en vue Workflow');
    return;
  }
  const sel = nodes.filter((n: any) => !!(n as any).selected);
  if (!sel.length) {
    setStatus('Sélection vide: sélectionne des nodes pour créer un Block');
    return;
  }
  const name = (window.prompt('Nom du Block (macro)') || '').trim();
  if (!name) return;
  if ((blocks as any)?.[name]) {
    const ok = window.confirm(`Un block '${name}' existe déjà. Écraser ?`);
    if (!ok) return;
  }

  const selIds = new Set(sel.map((n) => n.id));

  // Partition edges: internal + incoming + outgoing
  const internalEdges: Edge<EdgeData>[] = [];
  const incoming: Edge<EdgeData>[] = [];
  const outgoing: Edge<EdgeData>[] = [];
  const keepEdges: Edge<EdgeData>[] = [];

  for (const e of edges) {
    const sIn = selIds.has(e.source);
    const tIn = selIds.has(e.target);
    if (sIn && tIn) internalEdges.push(e);
    else if (!sIn && tIn) incoming.push(e);
    else if (sIn && !tIn) outgoing.push(e);
    else keepEdges.push(e);
  }

  // Create inner graph
  const innerEntry = selIds.has(entry) ? entry : sel[0].id;
  const innerWire = toWireGraph(sel as any, internalEdges as any, innerEntry);
  const innerLayout = buildLayout(sel as any);

  // IO mapping: one exposed handle per boundary edge (unique names)
  const usedIn = new Set<string>();
  const usedOut = new Set<string>();

  const ioInputs: any[] = [];
  const ioOutputs: any[] = [];

  const mkUnique = (base: string, used: Set<string>) => {
    let k = base;
    let i = 1;
    while (used.has(k)) { k = `${base}_${i}`; i++; }
    used.add(k);
    return k;
  };

  for (const e of incoming) {
    const dstPort = (e.targetHandle as any) || (e.data as any)?.dstPort || 'in';
    const nm = mkUnique(`${dstPort}__${e.target}`, usedIn);
    ioInputs.push({ name: nm, node: e.target, port: dstPort });
  }
  for (const e of outgoing) {
    const srcPort = (e.sourceHandle as any) || (e.data as any)?.srcPort || 'out';
    const nm = mkUnique(`${srcPort}__${e.source}`, usedOut);
    ioOutputs.push({ name: nm, node: e.source, port: srcPort });
  }

  // New block def
  const nextBlocks: any = { ...(blocks as any) };
  nextBlocks[name] = {
    version: 1,
    name,
    graph: innerWire,
    layout: innerLayout,
    io: { inputs: ioInputs, outputs: ioOutputs },
  };

  // Create block node position (centroid)
  let cx = 0, cy = 0;
  for (const n of sel) { cx += n.position.x; cy += n.position.y; }
  cx /= sel.length; cy /= sel.length;

  const blockId = normalizeId('b');
  const ports = { inPorts: ioInputs.map((x) => x.name).length ? ioInputs.map((x) => x.name) : ['in'],
                  outPorts: ioOutputs.map((x) => x.name).length ? ioOutputs.map((x) => x.name) : ['out'] };

  const blockNode: Node<OpNodeData> = {
    id: blockId,
    position: { x: cx, y: cy },
    type: 'opNode',
    data: {
      op: 'block.use',
      label: `Block: ${name}`,
      category: 'Blocks',
      color: (styleForCategory('Blocks')?.color || '#0ea5e9'),
      borderStyle: (styleForCategory('Blocks') as any)?.borderStyle || 'solid',
      paramsText: JSON.stringify({ name }, null, 2),
      __inPorts: ports.inPorts,
      __outPorts: ports.outPorts,
    },
  };

  // Rewire boundary edges to the block node
  const rewiredIncoming: Edge<EdgeData>[] = incoming.map((e, i) => {
    const portName = ioInputs[i]?.name || 'in';
    return {
      ...e,
      id: `e${e.source}-${blockId}-${Math.random().toString(16).slice(2)}`,
      target: blockId,
      targetHandle: portName,
      data: { ...(e.data as any), dstPort: portName },
    };
  });

  const rewiredOutgoing: Edge<EdgeData>[] = outgoing.map((e, i) => {
    const portName = ioOutputs[i]?.name || 'out';
    return {
      ...e,
      id: `e${blockId}-${e.target}-${Math.random().toString(16).slice(2)}`,
      source: blockId,
      sourceHandle: portName,
      data: { ...(e.data as any), srcPort: portName },
    };
  });

  // Build next main graph
  const nextNodes = nodes.filter((n: any) => !selIds.has(n.id)).concat([blockNode]);
  const nextEdges = keepEdges.concat(rewiredIncoming).concat(rewiredOutgoing);
  const nextEntry = selIds.has(entry) ? blockId : entry;

  applyingHistoryRef.current = true;
  setBlocks(nextBlocks);
  setNodes(nextNodes);
  setEdges(nextEdges);
  setEntry(nextEntry);
  setSelectedNode(null);
  setSelectedEdge(null);
  window.setTimeout(() => (applyingHistoryRef.current = false), 0);

  hist.push({ nodes: nextNodes, edges: nextEdges, entry: nextEntry, uiPrefs, blocks: nextBlocks });
  setStatus(`Block créé: ${name} (nodes=${sel.length}, in=${ioInputs.length}, out=${ioOutputs.length})`);
}

function openBlockEditor(name: string) {
  const bd: any = (blocks as any)?.[name];
  if (!bd || !bd.graph) {
    setStatus(`Block introuvable: ${name}`);
    return;
  }
  const main: Snapshot = { nodes, edges, entry, uiPrefs, blocks };
  const applied = applyWireToUI(bd.graph as any, bd.layout as any, catalog, uiPrefs, blocks);
  applyingHistoryRef.current = true;
  setNodes(applied.nodes);
  setEdges(applied.edges);
  setEntry(applied.entry);
  setSelectedNode(null);
  setSelectedEdge(null);
  setBlockEdit({ name, main });
  setView('block');
  window.setTimeout(() => (applyingHistoryRef.current = false), 0);
  setStatus(`Édition du block: ${name}`);
}

function cancelBlockEditor() {
  if (!blockEdit) return;
  applyingHistoryRef.current = true;
  setNodes(blockEdit.main.nodes);
  setEdges(blockEdit.main.edges);
  setEntry(blockEdit.main.entry);
  setUiPrefs(blockEdit.main.uiPrefs);
  setBlocks(blockEdit.main.blocks || {});
  setSelectedNode(null);
  setSelectedEdge(null);
  setBlockEdit(null);
  setView('workflow');
  window.setTimeout(() => (applyingHistoryRef.current = false), 0);
  setStatus('Édition du block annulée');
}

function saveBlockEditor() {
  if (!blockEdit) return;
  const name = blockEdit.name;
  const wire = toWireGraph(nodes, edges, entry);
  const layout = buildLayout(nodes);
  const nextBlocks: any = { ...(blockEdit.main.blocks || {}) };
  const prev = nextBlocks[name] || { version: 1, name, io: { inputs: [], outputs: [] } };
  nextBlocks[name] = { ...prev, name, graph: wire, layout };

  // Restore main workflow, with updated block registry
  const main = blockEdit.main;
  applyingHistoryRef.current = true;
  setBlocks(nextBlocks);
  setNodes(main.nodes);
  setEdges(main.edges);
  setEntry(main.entry);
  setUiPrefs(main.uiPrefs);
  setSelectedNode(null);
  setSelectedEdge(null);
  setBlockEdit(null);
  setView('workflow');
  window.setTimeout(() => (applyingHistoryRef.current = false), 0);

  hist.push({ nodes: main.nodes, edges: main.edges, entry: main.entry, uiPrefs: main.uiPrefs, blocks: nextBlocks });
  setStatus(`Block sauvegardé: ${name}`);
}


  function defaultOutBindingsForOp(opName: string): Record<string, string> {
    if (opName === 'llm.chat' || opName === 'llm.prompt') return { text: 'output.text' };
    if (opName === 'prompt.compose' || opName === 'prompt.load') return { text: 'output.text' };
    if (opName === 'transduce.parse_json') return { value: 'output.json' };
    return {};
  }

  function applyTemplateGraph(kind: 'minimal_llm' | 'chat_memory' | 'vector_memory') {
    if (nodes.length) {
      const ok = window.confirm('Appliquer un template remplacera le workflow actuel. Continuer ?');
      if (!ok) return;
    }

    const used = new Set<string>();
    for (const n of nodes) used.add(n.id);

    const alloc = (prefix: string = 'n') => {
      let id = `${prefix}_${Math.random().toString(16).slice(2, 10)}`;
      while (used.has(id)) id = `${prefix}_${Math.random().toString(16).slice(2, 10)}`;
      used.add(id);
      return id;
    };

    const makeNode = (id: string, opName: string, x: number, y: number, paramsObj: any) => {
      const meta = opMeta(opName);
      const cat = meta ? suggestCategory(meta) : 'Other';
      const st = styleForCategory(cat);
      const label = meta?.ui?.label ?? opName;
      const paramsText = JSON.stringify(paramsObj ?? {}, null, 2);
      return {
        id,
        position: { x, y },
        type: 'opNode',
        data: {
          op: opName,
          label,
          category: cat,
          color: st.color,
          borderStyle: st.borderStyle,
          paramsText,
        },
      } as Node<OpNodeData>;
    };

    const makeEdge0 = (src: string, dst: string, srcPort: string = 'out', dstPort: string = 'in') => {
      return {
        id: `e${src}-${dst}-${Math.random().toString(16).slice(2)}`,
        source: src,
        target: dst,
        sourceHandle: srcPort,
        targetHandle: dstPort,
        data: {
          whenText: '',
          gateText: '',
          srcPort,
          dstPort,
        },
      } as Edge<EdgeData>;
    };

    const x0 = 120;
    const y0 = 120;
    const dx = 260;

    let newNodes: Node<OpNodeData>[] = [];
    let newEdges: Edge<EdgeData>[] = [];
    let newEntry = '';

    if (kind === 'minimal_llm') {
      const n0 = alloc('n');
      const n1 = alloc('n');
      const n2 = alloc('n');
      newEntry = n0;
      newNodes = [
        makeNode(n0, 'input.user_text', x0, y0, { text: 'Bonjour BlockBus 👋' }),
        makeNode(n1, 'llm.chat', x0 + dx, y0, {
          system: 'Tu es un assistant utile et concis.',
          user: '$input.text',
          out: { text: 'output.text' },
        }),
        makeNode(n2, 'output.text', x0 + 2 * dx, y0, {}),
      ];
      newEdges = [makeEdge0(n0, n1, 'out', 'in'), makeEdge0(n1, n2, 'out', 'in')];
      setDevInputText('');
      setStatus('Template appliqué: Minimal LLM (input.user_text → llm.chat → output.text)');
    }

    if (kind === 'chat_memory') {
      const n0 = alloc('n');
      const n1 = alloc('n');
      const n2 = alloc('n');
      const n3 = alloc('n');
      const n4 = alloc('n');
      newEntry = n0;
      newNodes = [
        makeNode(n0, 'input.user_text', x0, y0, { text: 'Pose ta question ici…' }),
        makeNode(n1, 'memory.search', x0 + dx, y0, { scope: 'private:chat', query: '$input.text', k: 5 }),
        makeNode(n2, 'llm.chat', x0 + 2 * dx, y0, {
          system: 'Tu es un assistant utile. Utilise le contexte mémoire si pertinent.',
          user: 'Contexte (mémoire):\n{{memory.context}}\n\nQuestion:\n{{input.text}}',
          out: { text: 'output.text' },
        }),
        makeNode(n3, 'memory.add', x0 + 3 * dx, y0, {
          scope: 'private:chat',
          text: 'User: {{input.text}}\nAssistant: {{llm.text}}',
        }),
        makeNode(n4, 'output.text', x0 + 4 * dx, y0, {}),
      ];
      newEdges = [
        makeEdge0(n0, n1, 'out', 'in'),
        makeEdge0(n1, n2, 'out', 'in'),
        makeEdge0(n2, n3, 'out', 'in'),
        makeEdge0(n3, n4, 'out', 'in'),
      ];
      setDevInputText('');
      setStatus('Template appliqué: Chat + mémoire (search → chat → add)');
    }

    if (kind === 'vector_memory') {
      const snippet = `[vector]\nenabled = true\n\n# Optional: choose your embedder / store provider here (see docs)\n`;
      const n0 = alloc('n');
      const n1 = alloc('n');
      const n2 = alloc('n');
      const n3 = alloc('n');
      const n4 = alloc('n');
      newEntry = n0;
      newNodes = [
        makeNode(n0, 'input.user_text', x0, y0, { text: 'Question (vector)…' }),
        makeNode(n1, 'memory.embed_search', x0 + dx, y0, { scope: 'private:chat', query: '$input.text', k: 5 }),
        makeNode(n2, 'llm.chat', x0 + 2 * dx, y0, {
          system: 'Réponds en utilisant le contexte vectoriel si pertinent.',
          user: 'Contexte (vector):\n{{memory.embed_context}}\n\nQuestion:\n{{input.text}}',
          out: { text: 'output.text' },
        }),
        makeNode(n3, 'memory.embed_add', x0 + 3 * dx, y0, {
          scope: 'private:chat',
          text: 'User: {{input.text}}\nAssistant: {{llm.text}}',
        }),
        makeNode(n4, 'output.text', x0 + 4 * dx, y0, {}),
      ];
      newEdges = [
        makeEdge0(n0, n1, 'out', 'in'),
        makeEdge0(n1, n2, 'out', 'in'),
        makeEdge0(n2, n3, 'out', 'in'),
        makeEdge0(n3, n4, 'out', 'in'),
      ];
      setDevInputText('');
      setStatus('Template appliqué: Vector memory (embed_search + embed_add).\n\nPré-requis (blockbus.toml):\n' + snippet);
      // also export a snippet file for convenience
      downloadText('blockbus_vector_snippet.toml', snippet);
    }

	    const snapshot: Snapshot = { nodes: newNodes, edges: newEdges, entry: newEntry || 'n0', uiPrefs, blocks };
    hist.push(snapshot);
  }

  const selectedNodeMeta = useMemo(() => (selectedNode ? opMeta(selectedNode.data.op) : undefined), [selectedNode, catalog]);
  const flowView = useMemo(() => {
    // Always recompute dynamic port handles (tools.call outputs depend on params + project tool profiles).
    const toolSpecMap = new Map<string, any>();
    for (const t of catalog?.tools ?? []) {
      if (t?.name) toolSpecMap.set(String((t as any).name), (t as any).spec);
    }

    const expertMode = (uiPrefs.editor?.nodeMode ?? 'simple') === 'expert';
    const foldEnabled = !expertMode;

    const parseParamsText = (txt: string): any => {
      const parsed = safeJsonParse<any>(txt || "{}");
      return parsed.ok ? (parsed.value || {}) : {};
    };

    let baseNodes: Node<OpNodeData>[] = nodes.slice();
    let baseEdges: Edge<EdgeData>[] = edges.slice();

    // Build edge maps for folding (view-only)
    const nodeById = new Map<string, Node<OpNodeData>>();
    for (const n of nodes) nodeById.set(n.id, n);

    const outBySrc = new Map<string, Edge<EdgeData>[]>();
    const inByDst = new Map<string, Edge<EdgeData>[]>();
    for (const e of edges) {
      if (!outBySrc.has(e.source)) outBySrc.set(e.source, []);
      outBySrc.get(e.source)!.push(e);
      if (!inByDst.has(e.target)) inByDst.set(e.target, []);
      inByDst.get(e.target)!.push(e);
    }

    const hideIds = new Set<string>();
    const foldNodes: Node<OpNodeData>[] = [];
    const idMap = new Map<string, string>();
    for (const n of nodes) idMap.set(n.id, n.id);

    const mkEdge = (
      id: string,
      source: string,
      target: string,
      data: EdgeData,
      sourceHandle?: string,
      targetHandle?: string
    ): Edge<EdgeData> => {
      return {
        id,
        source,
        target,
        sourceHandle,
        targetHandle,
        data,
        selectable: false,
      } as any;
    };

    const styleFlow = styleForCategory('Flow');

    if (foldEnabled) {
      // ---- Fold structural kernel nodes (view-only) ----
      // Primary target: kernel.parallel_* family + kernel.fanin.
      // In Simple mode, we hide the structural nodes and show a compact fold node.
      const newEdges: Edge<EdgeData>[] = [];

      const bfsFindExit = (startId: string, branchName: string): string | null => {
        const q: string[] = [startId];
        const seen = new Set<string>();
        const limit = 2000;
        while (q.length && seen.size < limit) {
          const cur = q.shift()!;
          if (seen.has(cur)) continue;
          seen.add(cur);
          const n = nodeById.get(cur);
          if (n && n.data?.op === 'kernel.parallel_branch_exit') {
            const p = parseParamsText(n.data.paramsText);
            if (String(p?.branch || '') === branchName) return n.id;
          }
          for (const e of outBySrc.get(cur) || []) q.push(e.target);
        }
        return null;
      };

      // Fold parallel blocks emitted by the lowering pass (kernel.parallel_*).
      for (const initNode of nodes) {
        if (initNode.data?.op !== 'kernel.parallel_init') continue;
        const initId = initNode.id;
        const initParams = parseParamsText(initNode.data.paramsText);
        const branchNames: string[] = Array.isArray(initParams?.branches) ? initParams.branches.map((x: any) => String(x)) : [];
        if (!branchNames.length) continue;

        // Find first enter node from init
        const outs = outBySrc.get(initId) || [];
        const firstEnterEdge = outs.find((e) => (nodeById.get(e.target)?.data?.op || '') === 'kernel.parallel_branch_enter');
        if (!firstEnterEdge) continue;

        let curId = firstEnterEdge.target; // enter or commit as we progress
        const internals: string[] = [initId];
        const branches: Array<{ name: string; startId: string; endId: string | null; exitId: string | null }> = [];

        for (const expectedName of branchNames) {
          const enterNode = nodeById.get(curId);
          if (!enterNode || enterNode.data?.op !== 'kernel.parallel_branch_enter') break;

          const enterParams = parseParamsText(enterNode.data.paramsText);
          const name = String(enterParams?.branch || expectedName || '');

          internals.push(enterNode.id);

          const enterOuts = outBySrc.get(enterNode.id) || [];
          const startEdge = enterOuts.find((e) => !String(nodeById.get(e.target)?.data?.op || '').startsWith('kernel.parallel_'));
          const startId = startEdge ? startEdge.target : (enterOuts[0]?.target || '');
          if (!startId) break;

          const exitId = bfsFindExit(startId, name);
          let endId: string | null = null;
          if (exitId) {
            const ins = inByDst.get(exitId) || [];
            endId = ins.length ? (ins[0].source || null) : null;
          }

          branches.push({ name, startId, endId, exitId });

          if (!exitId) break;
          internals.push(exitId);

          const exitOuts = outBySrc.get(exitId) || [];
          const nextEdge = exitOuts.find((e) => {
            const op = nodeById.get(e.target)?.data?.op || '';
            return op === 'kernel.parallel_branch_enter' || op === 'kernel.parallel_commit';
          });
          if (!nextEdge) break;
          curId = nextEdge.target;
          const nextOp = nodeById.get(curId)?.data?.op || '';
          if (nextOp === 'kernel.parallel_commit') break;
        }

        const commitNode = nodeById.get(curId);
        if (!commitNode || commitNode.data?.op !== 'kernel.parallel_commit') continue;
        const commitId = commitNode.id;
        internals.push(commitId);

        const foldId = `fold.parallel.${initId}`;

        // Hide internal structural nodes
        for (const nid of internals) {
          hideIds.add(nid);
          idMap.set(nid, foldId);
        }

        // Fold node position: midpoint init/commit
        const x = (initNode.position.x + commitNode.position.x) / 2;
        const y = (initNode.position.y + commitNode.position.y) / 2;

        const branchHandles = branches.map((b) => b.name);
        const foldInPorts = ['in', ...branchHandles];
        const foldOutPorts = ['out', ...branchHandles];

        foldNodes.push({
          id: foldId,
          type: 'opNode',
          position: { x, y },
          draggable: false,
          connectable: false,
          selectable: true,
          data: {
            op: 'fold.parallel',
            label: `Parallel (${branches.length})`,
            category: 'Flow',
            color: styleFlow.color,
            borderStyle: 'dashed',
            paramsText: JSON.stringify(
              {
                kind: 'parallel',
                init: initId,
                commit: commitId,
                branches: branches.map((b) => ({ name: b.name, start: b.startId, end: b.endId })),
              },
              null,
              2
            ),
            __inPorts: foldInPorts,
            __outPorts: foldOutPorts,
          },
        } as any);

        // Redirect incoming edges to init -> fold
        for (const e of inByDst.get(initId) || []) {
          if (internals.includes(e.source)) continue;
          newEdges.push(
            mkEdge(
              `fold.e.in.${foldId}.${e.source}.${initId}`,
              e.source,
              foldId,
              { whenText: (e.data as any)?.whenText || '', gateText: (e.data as any)?.gateText || '', srcPort: (e.data as any)?.srcPort || '', dstPort: 'in' },
              (e as any).sourceHandle,
              'in'
            )
          );
        }

        // Redirect outgoing edges from commit -> fold
        for (const e of outBySrc.get(commitId) || []) {
          if (internals.includes(e.target)) continue;
          newEdges.push(
            mkEdge(
              `fold.e.out.${foldId}.${commitId}.${e.target}`,
              foldId,
              e.target,
              { whenText: (e.data as any)?.whenText || '', gateText: (e.data as any)?.gateText || '', srcPort: 'out', dstPort: (e.data as any)?.dstPort || '' },
              'out',
              (e as any).targetHandle
            )
          );
        }

        // Show branch fan-out / fan-in in the view
        for (const b of branches) {
          if (b.startId) {
            newEdges.push(
              mkEdge(
                `fold.e.branch.start.${foldId}.${b.name}.${b.startId}`,
                foldId,
                b.startId,
                { whenText: '', gateText: '', srcPort: b.name, dstPort: '' },
                b.name,
                undefined
              )
            );
          }
          if (b.endId) {
            newEdges.push(
              mkEdge(
                `fold.e.branch.end.${foldId}.${b.name}.${b.endId}`,
                b.endId,
                foldId,
                { whenText: '', gateText: '', srcPort: '', dstPort: b.name },
                undefined,
                b.name
              )
            );
          }
        }
      }

      // Fold kernel.fanin (single-node structural)
      for (const n of nodes) {
        if (n.data?.op !== 'kernel.fanin') continue;
        const kid = n.id;
        const foldId = `fold.fanin.${kid}`;
        hideIds.add(kid);
        idMap.set(kid, foldId);

        foldNodes.push({
          id: foldId,
          type: 'opNode',
          position: { ...n.position },
          draggable: false,
          connectable: false,
          selectable: true,
          data: {
            op: 'fold.fanin',
            label: 'Fanin',
            category: 'Flow',
            color: styleFlow.color,
            borderStyle: 'dashed',
            paramsText: JSON.stringify({ kind: 'fanin', kernel_node: kid, params: parseParamsText(n.data.paramsText) }, null, 2),
            __inPorts: ['in'],
            __outPorts: ['out'],
          },
        } as any);

        for (const e of inByDst.get(kid) || []) {
          if (hideIds.has(e.source)) continue;
          newEdges.push(
            mkEdge(
              `fold.e.fanin.in.${foldId}.${e.source}.${kid}`,
              e.source,
              foldId,
              { whenText: (e.data as any)?.whenText || '', gateText: (e.data as any)?.gateText || '', srcPort: (e.data as any)?.srcPort || '', dstPort: 'in' },
              (e as any).sourceHandle,
              'in'
            )
          );
        }
        for (const e of outBySrc.get(kid) || []) {
          if (hideIds.has(e.target)) continue;
          newEdges.push(
            mkEdge(
              `fold.e.fanin.out.${foldId}.${kid}.${e.target}`,
              foldId,
              e.target,
              { whenText: (e.data as any)?.whenText || '', gateText: (e.data as any)?.gateText || '', srcPort: 'out', dstPort: (e.data as any)?.dstPort || '' },
              'out',
              (e as any).targetHandle
            )
          );
        }
      }

      // Keep only edges that do not touch hidden kernel nodes, then add fold edges.
      const keptEdges = edges.filter((e) => !hideIds.has(e.source) && !hideIds.has(e.target));
      const allEdges = keptEdges.concat(newEdges);

      // Dedupe view edges (by source/target/handles + when/gate)
      const seenE = new Set<string>();
      const dedup: Edge<EdgeData>[] = [];
      for (const e of allEdges) {
        const sh = (e as any).sourceHandle || '';
        const th = (e as any).targetHandle || '';
        const k = `${e.source}|${e.target}|${sh}|${th}|${(e.data as any)?.whenText || ''}|${(e.data as any)?.gateText || ''}`;
        if (seenE.has(k)) continue;
        seenE.add(k);
        dedup.push(e);
      }

      baseNodes = nodes.filter((n) => !hideIds.has(n.id)).concat(foldNodes);
      baseEdges = dedup;
    }

    // Port computation
    const getToolName = (paramsText: string): string => {
      const parsed = safeJsonParse<any>(paramsText || "{}");
      if (!parsed.ok) return "";
      const params = parsed.value;
      const prof = params?.profile || params?.tool_profile;
      if (typeof prof === 'string') {
        const p = uiPrefs.project.tools?.profiles?.[prof];
        if (p?.tool) return String(p.tool);
      }
      const name = params?.name || params?.tool;
      return typeof name === 'string' ? name : "";
    };

    const computePorts = (opName: string, paramsText: string): { inPorts: string[]; outPorts: string[] } => {
      const meta = opMeta(opName);
      const inPorts = Object.keys(meta?.spec?.in_ports ?? {});
      const outPorts = Object.keys(meta?.spec?.out_ports ?? {});
      if (!inPorts.length) inPorts.push('in');
      if (!outPorts.length) outPorts.push('out');
      if (opName === 'tools.call') {
        const tname = getToolName(paramsText);
        const ts = tname ? toolSpecMap.get(tname) : null;
        const outs = ts?.outputs;
        if (Array.isArray(outs)) {
          for (const o of outs) {
            const nm = String((o as any)?.name || 'out');
            if (nm && nm !== 'out') {
              const pid = `out.${nm}`;
              if (!outPorts.includes(pid)) outPorts.push(pid);
            }
          }
        }
      }
      return { inPorts, outPorts };
    };

    // Run highlight mapping (if folded view, map internal -> fold)
    const touched0 = new Set(runHighlight.touchedNodeIds || []);
    const mappedTouched = new Set<string>();
    for (const nid of touched0) mappedTouched.add(idMap.get(nid) || nid);
    const mappedActive = runHighlight.activeNodeId ? (idMap.get(runHighlight.activeNodeId) || runHighlight.activeNodeId) : null;

    const finalNodes = baseNodes.map((n) => {
      const isFold = String(n.id).startsWith('fold.') || String(n.data?.op || '').startsWith('fold.');
      const ports = isFold
        ? { inPorts: (n.data.__inPorts || ['in']), outPorts: (n.data.__outPorts || ['out']) }
        : computePorts(n.data.op, n.data.paramsText);
      const runPatch = view === 'run' ? { __runActive: n.id === mappedActive, __runTouched: mappedTouched.has(n.id) } : {};
      return {
        ...n,
        data: {
          ...n.data,
          __inPorts: ports.inPorts,
          __outPorts: ports.outPorts,
          ...runPatch,
        },
      };
    });

    let finalEdges: Edge<EdgeData>[] = baseEdges;

    // Highlight edge in run mode (best-effort, supports folded mapping)
    if (view === 'run') {
      const le = runHighlight.lastEdge;
      const ms = le ? (idMap.get(le.src) || le.src) : '';
      const md = le ? (idMap.get(le.dst) || le.dst) : '';
      finalEdges = baseEdges.map((e) => {
        const match = le && e.source === ms && e.target === md;
        if (!match) return e;
        const stroke = le.kind === 'blocked' ? '#ef4444' : '#10b981';
        return {
          ...e,
          animated: true,
          style: { ...(e.style as any), stroke, strokeWidth: 3 },
        };
      });
    }

    return { nodes: finalNodes, edges: finalEdges };
  }, [nodes, edges, view, runHighlight, catalog, uiPrefs]);

  const flowNodes = flowView.nodes;
  const flowEdges = flowView.edges;

  const projectTomlSnippet = useMemo(() => {
    const p = uiPrefs.project;
    const tomlVal = (v: any): string => {
      if (v === null || v === undefined) return '""';
      if (typeof v === 'number' || typeof v === 'boolean') return String(v);
      // fallback: stringify
      return `"${String(v).replace(/\\/g, "\\\\").replace(/\"/g, "\\\"")}"`;
    };
    const lines: string[] = [];
    lines.push("[llm]");
    lines.push(`default_profile = \"${p.llm.default}\"`);
    for (const [name, prof] of Object.entries(p.llm.profiles)) {
      lines.push("");
      lines.push(`[llm.profiles.${name}]`);
      lines.push(`provider = \"${prof.provider}\"`);
      lines.push(`model = \"${prof.model}\"`);
      if (prof.base_url) lines.push(`base_url = \"${prof.base_url}\"`);
      if (prof.api_key_env) lines.push(`api_key_env = \"${prof.api_key_env}\"`);
    }
    if (Object.keys(p.vars).length) {
      lines.push("");
      lines.push("[vars]");
      for (const [k, v] of Object.entries(p.vars)) lines.push(`${k} = \"${v.replace(/\"/g, "\\\"")}\"`);
    }

    const toolProfiles = p.tools?.profiles ?? {};
    if (Object.keys(toolProfiles).length) {
      lines.push("");
      lines.push("[tools]");
      lines.push("# Tool profiles (project-level state/config). The UI exports snippets; it does not edit your repo automatically.");
      for (const [name, prof] of Object.entries(toolProfiles)) {
        if (!prof?.tool) continue;
        lines.push("");
        lines.push(`[tools.profiles.${name}]`);
        lines.push(`tool = ${tomlVal(prof.tool)}`);
        const st = (prof as any).state || {};
        if (st && typeof st === 'object' && Object.keys(st).length) {
          lines.push("");
          lines.push(`[tools.profiles.${name}.state]`);
          for (const [k, v] of Object.entries(st)) {
            lines.push(`${k} = ${tomlVal(v)}`);
          }
        }
      }
    }
    return lines.join("\n") + "\n";
  }, [uiPrefs]);

  function exportProjectSettings() {
    downloadText("project_settings.json", JSON.stringify(uiPrefs.project, null, 2));
    downloadText("blockbus.toml.snippet", projectTomlSnippet);
    setStatus("Paramètres projet exportés (project_settings.json + blockbus.toml.snippet)");
  }

  function exportLlmCommands() {
    const p = uiPrefs.project;
    const lines: string[] = [];
    for (const [name, prof] of Object.entries(p.llm.profiles)) {
      lines.push(
        [
          "blockbus llm create",
          "-n",
          name,
          "-p",
          prof.provider,
          "-m",
          prof.model || "\"\"",
          prof.base_url ? `--base-url ${prof.base_url}` : "",
          prof.api_key_env ? `--api-key-env ${prof.api_key_env}` : "",
        ]
          .filter(Boolean)
          .join(" ")
      );
    }
    lines.push(`blockbus llm set-default ${p.llm.default}`);
    downloadText("llm_commands.txt", lines.join("\n") + "\n");
    setStatus("Commandes LLM exportées (llm_commands.txt)");
  }

  const updateCategoryStyle = useCallback(
    (cat: string, patch: Partial<CategoryStyle>) => {
      setUiPrefs((p) => ({
        ...p,
        categoryStyles: {
          ...p.categoryStyles,
          [cat]: { ...(p.categoryStyles[cat] || { color: "#111827", borderStyle: "solid" }), ...patch },
        },
      }));
      // update existing nodes of that category
      setNodes((nds) =>
        nds.map((n) =>
          n.data.category === cat
            ? { ...n, data: { ...n.data, color: patch.color ?? n.data.color, borderStyle: patch.borderStyle ?? n.data.borderStyle } }
            : n
        )
      );
    },
    [setNodes]
  );

  function applyNodeOpChange(nodeId: string, op: string) {
    const meta = opMeta(op);
    const cat = meta ? suggestCategory(meta) : "Other";
    const st = styleForCategory(cat);
    const label = meta?.ui?.label ?? op;
    setNodes((nds) =>
      nds.map((n) =>
        n.id === nodeId
          ? {
              ...n,
              data: {
                ...n.data,
                op,
                label,
                category: cat,
                color: st.color,
                borderStyle: st.borderStyle,
                // do NOT auto-overwrite params
              },
            }
          : n
      )
    );
    setSelectedNode((sn) => (sn && sn.id === nodeId ? { ...sn, data: { ...sn.data, op, label, category: cat, color: st.color } } : sn));
  }

  return (
    <div style={{ display: "flex", height: "100vh", fontFamily: "system-ui, sans-serif" }}>
      <div style={{ width: 360, borderRight: "1px solid #ddd", padding: 12, overflow: "auto" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <h2 style={{ margin: 0 }}>BlockBux Studio</h2>
          <div style={{ display: "flex", gap: 6 }}>
            <button onClick={() => setView("workflow")} disabled={view === "workflow"}>
              Workflow
            </button>
            <button onClick={() => setView("run")} disabled={view === "run"}>
              Run
            </button>
            <button onClick={() => setView("packs")} disabled={view === "packs"} title="Packs/plugins installés + capabilities">
              Packs
            </button>
            <button onClick={() => setView("settings")} disabled={view === "settings"}>
              Projet
            </button>
            {blockEdit ? (
              <button onClick={() => setView("block")} disabled={view === "block"} title="Édition d'un Block (macro)">
                Block
              </button>
            ) : null}
          </div>
        </div>

        <div style={{ marginTop: 10, display: "flex", gap: 6, flexWrap: "wrap" }}>
          <button onClick={() => resetWorkflow(false)} title="Nettoyer le workflow (graph)">🧹 Clean workflow</button>
          <button onClick={() => resetWorkflow(true)} title="Reset total (workflow + préférences)">💥 Reset tout</button>
          <button onClick={hist.undo} disabled={!hist.canUndo} title="Ctrl/Cmd+Z">
            ↶ Undo
          </button>
          <button onClick={hist.redo} disabled={!hist.canRedo} title="Ctrl/Cmd+Y">
            ↷ Redo
          </button>
        </div>

        <section style={{ marginTop: 14, marginBottom: 14 }}>
          <div style={{ fontWeight: 700, marginBottom: 6 }}>Fichiers</div>
          <label style={{ display: "block", marginBottom: 8 }}>
            Charger graph/layout/prefs
            <input type="file" multiple accept=".json" onChange={(e) => loadGraphFiles(e.target.files)} />
          </label>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button onClick={saveGraph}>Exporter graph.json</button>
            <button onClick={saveWorkspace}>Exporter workspace</button>
          </div>
          <div style={{ marginTop: 8 }}>
            <label style={{ display: "block" }}>
              Charger ui_catalog.json
              <input type="file" accept=".json" onChange={(e) => loadCatalogFile(e.target.files?.[0] ?? null)} />
            </label>
          </div>
        </section>

        {view === "workflow" ? (
          <>
            <section style={{ marginBottom: 14 }}>
              <div style={{ fontWeight: 700, marginBottom: 6 }}>Templates</div>
              <div style={{ fontSize: 12, opacity: 0.8, marginBottom: 8 }}>
                Ces boutons génèrent un <b>graph</b> (plusieurs ops reliées). Aucun node composite.
              </div>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <button onClick={() => applyTemplateGraph('minimal_llm')} title="input.user_text → llm.chat → output.text">
                  Minimal LLM
                </button>
                <button onClick={() => applyTemplateGraph('chat_memory')} title="input.user_text → memory.search → llm.chat → memory.add → output.text">
                  Chat + mémoire
                </button>
                <button onClick={() => applyTemplateGraph('vector_memory')} title="Vector: embed_search + embed_add (pré-requis TOML)">
                  Vector (LT)
                </button>
              </div>

            </section>

            <section style={{ marginBottom: 14 }}>
              <div style={{ fontWeight: 700, marginBottom: 6 }}>Blocks (macros)</div>
              <div style={{ fontSize: 12, opacity: 0.8, marginBottom: 8 }}>
                Réutilise un sous-graphe comme un bloc. Un Block est <b>déplié</b> avant exécution.
              </div>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <button onClick={createBlockFromSelection} title="Créer un Block à partir de la sélection">
                  Build Block (from selection)
                </button>
                <button onClick={loadBlocksFromProjectNow} title="Charge les blocks depuis <project>/.blockbus/blocks.json (Dev API)">
                  ⤓ Load from project
                </button>
                <button onClick={saveBlocksToProjectNow} title="Sauvegarde les blocks dans <project>/.blockbus/blocks.json (Dev API, WRITE requis)">
                  ⤒ Save to project
                </button>
              </div>
              <label style={{ marginTop: 8, display: 'flex', gap: 8, alignItems: 'center', fontSize: 12 }} title="Active l'écriture via /api/dev/blocks (DEV uniquement).">
                <input type="checkbox" checked={devWriteArmed} onChange={(e) => setDevWriteArmed(e.target.checked)} />
                <span style={{ fontWeight: 700, color: devWriteArmed ? '#b91c1c' : '#6b7280' }}>WRITE</span>
                <span style={{ opacity: 0.75 }}>Autoriser la sauvegarde dans le projet (dev only)</span>
              </label>
              {Object.keys(blocks || {}).length ? (
                <div style={{ marginTop: 10, display: "flex", flexWrap: "wrap", gap: 6 }}>
                  {Object.keys(blocks || {})
                    .sort()
                    .map((bn) => (
                      <button
                        key={bn}
                        onClick={() => addBlockUseNode(bn)}
                        title="Ajouter ce Block au workflow"
                        style={{
                          border: `2px solid ${(styleForCategory('Blocks') as any).color || '#0ea5e9'}`,
                          borderRadius: 10,
                          padding: "6px 10px",
                          background: "white",
                        }}
                      >
                        {bn}
                      </button>
                    ))}
                </div>
              ) : (
                <div style={{ marginTop: 8, fontSize: 12, opacity: 0.75 }}>
                  Aucun Block enregistré. Sélectionne des nodes puis “Build Block”.
                </div>
              )}
            </section>

            <section style={{ marginBottom: 14 }}>
              <div style={{ fontWeight: 700, marginBottom: 6 }}>Palette</div>
              {catalog ? (
                <div>
                  {hoverOp ? (
                    <div style={{ padding: 10, border: "1px solid #eee", borderRadius: 8, marginBottom: 10, background: "#fafafa" }}>
                      <div style={{ fontWeight: 700 }}>{hoverOp.ui?.label ?? hoverOp.name}</div>
                      <div style={{ fontSize: 12, opacity: 0.8, marginTop: 4 }}>{hoverOp.spec?.summary || (hoverOp.spec as any)?.description || hoverOp.ui?.help || ""}</div>
                      <div style={{ fontSize: 11, opacity: 0.7, marginTop: 6 }}>op: {hoverOp.name}</div>
                    </div>
                  ) : null}
                  {opsByCategory.map(([cat, ops]) => {
                    const st = styleForCategory(cat);
                    return (
                      <div key={cat} style={{ marginBottom: 12 }}>
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                          <div style={{ fontSize: 12, opacity: 0.8, marginBottom: 4 }}>
                            <span
                              style={{
                                borderLeft: `6px solid ${st.color}`,
                                paddingLeft: 8,
                                fontWeight: 700,
                              }}
                            >
                              {cat}
                            </span>
                          </div>
                          <button
                            title="Éditer l'apparence du module"
                            onClick={() => {
                              const nextColor = window.prompt(`Couleur hex pour ${cat}`, st.color) || st.color;
                              const nextBorder = (window.prompt(`Bordure pour ${cat} (solid|dashed|dotted)`, st.borderStyle || "solid") ||
                                st.borderStyle ||
                                "solid") as any;
                              updateCategoryStyle(cat, { color: nextColor, borderStyle: nextBorder });
                            }}
                          >
                            ✎
                          </button>
                        </div>
                        <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                          {ops.map((op) => {
                            const label = op.ui?.label ?? op.name;
                            return (
                              <button
                                key={op.name}
                                onClick={() => addOpNode(op.name)}
                                onMouseEnter={() => setHoverOp(op)}
                                onMouseLeave={() => setHoverOp(null)}
                                title={op.spec?.summary || (op.spec as any)?.description || op.ui?.help || op.name}
                                style={{
                                  border: `2px ${st.borderStyle || "solid"} ${st.color}`,
                                  borderRadius: 10,
                                  padding: "6px 10px",
                                  background: "white",
                                }}
                              >
                                {label}
                              </button>
                            );
                          })}
                        </div>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <div style={{ fontSize: 13, opacity: 0.8 }}>
                  Charge un <code>ui_catalog.json</code> généré par :
                  <pre style={{ whiteSpace: "pre-wrap" }}>blockbus catalog export --project . --out ui_catalog.json</pre>
                </div>
              )}
            </section>

            <section style={{ marginBottom: 14 }}>
              <div style={{ fontWeight: 700, marginBottom: 6 }}>Run</div>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <button onClick={showRunCommand}>Exporter commande run</button>
                <button onClick={validateParams}>Valider JSON</button>
              </div>
              <div style={{ marginTop: 6, fontSize: 12, opacity: 0.75 }}>
                Par défaut : export → exécution via CLI. Optionnel : exécution via l’onglet <b>Run</b> avec la Dev API.
              </div>
            </section>
            <section style={{ marginBottom: 14 }}>
              <div style={{ fontWeight: 700, marginBottom: 6 }}>Assistant</div>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <button onClick={() => {
                  if (!catalog) { setStatus('Charge un ui_catalog.json pour activer les suggestions'); return; }
                  if (nodes.length < 2) { setStatus('Ajoute au moins 2 nodes'); return; }
                  if (!selectedNode) setSuggestMode('all');
                  else if (suggestMode !== 'selected-source' && suggestMode !== 'selected-target') setSuggestMode('selected-source');
                  setSuggestOpen(true);
                }}
                title="Proposer des edges compatibles (directs ou via transducers)">🧠 Suggest edges</button>
              </div>
              <div style={{ marginTop: 6, fontSize: 12, opacity: 0.75 }}>
                Propositions basées sur <code>in_ports/out_ports</code>, ToolSpec.outputs et transducers.
              </div>
            </section>

            <section style={{ marginBottom: 14 }}>
              <div style={{ fontWeight: 700, marginBottom: 6 }}>Entry</div>
              <input value={entry} onChange={(e) => setEntry(e.target.value)} style={{ width: "100%" }} />
            </section>

            <section>
              <div style={{ fontWeight: 700, marginBottom: 6 }}>Éditeur</div>
              {selectedNode ? (
                <div>
                  <div style={{ fontSize: 12, opacity: 0.8 }}>
                    Node <b>{selectedNode.id}</b>
                  </div>
                  {selectedNode.id.startsWith('fold.') ? (
                    <div style={{ marginTop: 8, padding: 10, borderRadius: 10, border: '1px solid #fde68a', background: '#fffbeb', fontSize: 12 }}>
                      <div style={{ fontWeight: 800 }}>Bloc plié (structurel)</div>
                      <div style={{ marginTop: 6, opacity: 0.9 }}>
                        Ce node est une <b>vue compactée</b> (fold) de noeuds <code>kernel.*</code> générés par le lowering.
                        Il est <b>view-only</b> en mode Simple. Passe en <b>Expert</b> pour inspecter/éditer la structure interne.
                      </div>
                      <div style={{ marginTop: 8 }}>
                        <button onClick={() => setUiPrefs((p) => ({ ...p, editor: { ...(p.editor || {}), nodeMode: 'expert' } }))}>
                          Passer en Expert
                        </button>
                      </div>
                    </div>
                  ) : null}

                  <div style={{ marginTop: 8, padding: 10, border: "1px solid #eee", borderRadius: 10, background: "#fafafa" }}>
                    <div style={{ fontWeight: 700 }}>{selectedNode.data.label}</div>
                    <div style={{ fontSize: 12, opacity: 0.8, marginTop: 4 }}>
                      {selectedNodeMeta?.spec?.summary || (selectedNodeMeta?.spec as any)?.description || selectedNodeMeta?.ui?.help || ""}
                    </div>
                    {selectedNodeMeta?.spec?.in_ports ? (
                      <div style={{ fontSize: 11, opacity: 0.75, marginTop: 6 }}>
                        in_ports: {Object.keys(selectedNodeMeta.spec.in_ports).join(", ") || "-"}
                      </div>
                    ) : null}
                    {selectedNodeMeta?.spec?.out_ports ? (
                      <div style={{ fontSize: 11, opacity: 0.75, marginTop: 2 }}>
                        out_ports: {Object.keys(selectedNodeMeta.spec.out_ports).join(", ") || "-"}
                      </div>
                    ) : null}
                  </div>

                  <div style={{ marginTop: 10 }}>
                    <div style={{ fontSize: 12, opacity: 0.7 }}>op</div>
                    <input
                      value={selectedNode.data.op}
                      onChange={(e) => applyNodeOpChange(selectedNode.id, e.target.value)}
                      disabled={selectedNode.id.startsWith('fold.')}
                      style={{ width: "100%" }}
                    />
                  </div>

                  <div style={{ marginTop: 10 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                        <div style={{ fontSize: 12, opacity: 0.7 }}>params</div>
                        <div style={{ display: "flex", gap: 6 }}>
                          <button
                            onClick={() => setUiPrefs((p) => ({ ...p, editor: { ...(p.editor || {}), nodeMode: 'simple' } }))}
                            disabled={(uiPrefs.editor?.nodeMode ?? 'simple') === 'simple'}
                            title="Mode Simple: formulaire + out bindings + folding des kernel.* structurels (graphe plus lisible)"
                          >
                            Simple
                          </button>
                          <button
                            onClick={() => setUiPrefs((p) => ({ ...p, editor: { ...(p.editor || {}), nodeMode: 'expert' } }))}
                            disabled={(uiPrefs.editor?.nodeMode ?? 'simple') === 'expert'}
                            title="Mode Expert: JSON brut visible + noeuds kernel.* structurels inspectables"
                          >
                            Expert
                          </button>
                        </div>
                      </div>
                      <button
                        title="Préremplir depuis inputs_schema"
                        disabled={selectedNode.id.startsWith('fold.') || !selectedNodeMeta?.spec?.inputs_schema}
                        onClick={() => {
                          const tpl = paramsTemplateForOp(selectedNode.data.op);
                          setNodes((nds) => nds.map((n) => (n.id === selectedNode.id ? { ...n, data: { ...n.data, paramsText: tpl } } : n)));
                          setSelectedNode((sn) => (sn ? { ...sn, data: { ...sn.data, paramsText: tpl } } : sn));
                        }}
                      >
                        ⇥ Préremplir
                      </button>
                      <button
                        title="Supprimer les overrides (hérite du profil/projet)"
                        onClick={() => {
                          const keys = (selectedNodeMeta?.ui as any)?.reset_keys as string[] | undefined;
                          if (!keys || !keys.length) return;
                          const parsed = safeJsonParse<any>(selectedNode.data.paramsText || "{}");
                          if (!parsed.ok) { setStatus(`Reset overrides: JSON invalide: ${parsed.error}`); return; }
                          const obj = parsed.value || {};
                          const nextObj: any = { ...obj };
                          for (const k of keys) { delete nextObj[k]; }
                          const paramsText = JSON.stringify(nextObj ?? {}, null, 2);
                          setNodes((nds) => nds.map((n) => (n.id === selectedNode.id ? { ...n, data: { ...n.data, paramsText } } : n)));
                          setSelectedNode((sn) => (sn ? { ...sn, data: { ...sn.data, paramsText } } : sn));
                          setStatus('Overrides supprimés (héritage projet)');
                        }}
                        disabled={selectedNode.id.startsWith('fold.') || !((selectedNodeMeta?.ui as any)?.reset_keys && (selectedNodeMeta?.ui as any)?.reset_keys.length)}
                      >
                        Reset overrides
                      </button>
                    </div>
                    {selectedNodeMeta?.spec?.inputs_schema ? (
                      (() => {
                        const parsed = safeJsonParse<any>(selectedNode.data.paramsText || "{}");
                        if (!parsed.ok) {
                          return (
                            <div style={{ marginTop: 8, fontSize: 12, opacity: 0.8 }}>
                              ⚠️ JSON invalide — formulaire désactivé: {parsed.error}
                            </div>
                          );
                        }
                        return (
                          <div style={{ marginTop: 8 }}>
                            <SchemaForm
                              schema={selectedNodeMeta.spec.inputs_schema}
                              value={parsed.value}
                              allowedKeys={(uiPrefs.editor?.nodeMode ?? "simple") === "simple" ? (uiHints?.ops?.[selectedNode.data.op]?.essential_params as any) : undefined}
                              onChange={(nextObj) => {
                                const paramsText = JSON.stringify(nextObj ?? {}, null, 2);
                                setNodes((nds) => nds.map((n) => (n.id === selectedNode.id ? { ...n, data: { ...n.data, paramsText } } : n)));
                                setSelectedNode((sn) => (sn ? { ...sn, data: { ...sn.data, paramsText } } : sn));
                              }}
                            />
                          </div>
                        );
                      })()
                    ) : null}

                    {(() => {
                      const parsed = safeJsonParse<any>(selectedNode.data.paramsText || "{}");
                      if (!parsed.ok) return null;
                      const obj = parsed.value || {};
                      const out0 = (obj && typeof obj === 'object') ? (obj as any).out : null;
                      const rows: { key: string; path: string }[] = [];
                      if (out0 && typeof out0 === 'object') {
                        for (const [k, v] of Object.entries<any>(out0)) {
                          if (Array.isArray(v)) {
                            for (const d of v) rows.push({ key: String(k), path: String(d) });
                          } else {
                            rows.push({ key: String(k), path: String(v) });
                          }
                        }
                      }

                      const applyObj = (nextObj: any) => {
                        const paramsText = JSON.stringify(nextObj ?? {}, null, 2);
                        setNodes((nds) => nds.map((n) => (n.id === selectedNode.id ? { ...n, data: { ...n.data, paramsText } } : n)));
                        setSelectedNode((sn) => (sn ? { ...sn, data: { ...sn.data, paramsText } } : sn));
                      };

                      const rebuildOut = (nextRows: { key: string; path: string }[]) => {
                        const outMap: any = {};
                        for (const r of nextRows) {
                          const k = (r.key || '').trim();
                          const p = (r.path || '').trim();
                          if (!k || !p) continue;
                          const cur = outMap[k];
                          if (cur === undefined) outMap[k] = p;
                          else if (Array.isArray(cur)) cur.push(p);
                          else outMap[k] = [cur, p];
                        }
                        const nextObj = { ...(obj as any) };
                        if (Object.keys(outMap).length) (nextObj as any).out = outMap;
                        else delete (nextObj as any).out;
                        applyObj(nextObj);
                      };

                      const onReset = () => {
                        const defs = defaultOutBindingsForOp(selectedNode.data.op);
                        const nextObj = { ...(obj as any) };
                        if (defs && Object.keys(defs).length) (nextObj as any).out = defs;
                        else delete (nextObj as any).out;
                        applyObj(nextObj);
                      };

                      const onAdd = () => {
                        const baseKey = 'new';
                        let k = baseKey;
                        let i = 1;
                        const existing = new Set(rows.map((r) => r.key));
                        while (existing.has(k)) { k = `${baseKey}${i}`; i++; }
                        const nextRows = rows.concat([{ key: k, path: 'output.text' }]);
                        rebuildOut(nextRows);
                      };

                      return (
                        <div style={{ marginTop: 10, padding: 10, border: "1px solid #eee", borderRadius: 10, background: "#fafafa" }}>
                          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                            <div style={{ fontWeight: 800, fontSize: 12, opacity: 0.85 }}>Out bindings</div>
                            <div style={{ display: "flex", gap: 6 }}>
                              <button onClick={onReset} title="Remettre les defaults">Reset to defaults</button>
                              <button onClick={onAdd} title="Ajouter une binding">+ Add</button>
                            </div>
                          </div>
                          <div style={{ fontSize: 12, opacity: 0.75, marginTop: 4 }}>
                            Mapping <code>out: &#123; key: env.path &#125;</code> — c’est un <b>paramètre d’op</b>, pas une gate.
                          </div>

                          {rows.length ? (
                            <div style={{ marginTop: 8, display: "flex", flexDirection: "column", gap: 6 }}>
                              {rows.map((r, idx) => (
                                <div key={idx} style={{ display: "flex", gap: 8, alignItems: "center" }}>
                                  <input
                                    value={r.key}
                                    onChange={(e) => {
                                      const next = rows.slice();
                                      next[idx] = { ...next[idx], key: e.target.value };
                                      rebuildOut(next);
                                    }}
                                    style={{ width: 110 }}
                                    placeholder="key"
                                  />
                                  <input
                                    value={r.path}
                                    onChange={(e) => {
                                      const next = rows.slice();
                                      next[idx] = { ...next[idx], path: e.target.value };
                                      rebuildOut(next);
                                    }}
                                    style={{ flex: 1 }}
                                    placeholder="output.text"
                                  />
                                  <button
                                    onClick={() => {
                                      const next = rows.slice();
                                      next.splice(idx, 1);
                                      rebuildOut(next);
                                    }}
                                    title="Supprimer"
                                  >
                                    🗑
                                  </button>
                                </div>
                              ))}
                            </div>
                          ) : (
                            <div style={{ marginTop: 8, fontSize: 12, opacity: 0.75 }}>Aucune binding. Clique “Reset to defaults” ou “+ Add”.</div>
                          )}
                        </div>
                      );
                    })()}


                    {(uiPrefs.editor?.nodeMode ?? 'simple') === 'expert' ? (
                      <textarea
                        value={selectedNode.data.paramsText}
                        onChange={(e) => {
                          const paramsText = e.target.value;
                          setNodes((nds) =>
                            nds.map((n) => (n.id === selectedNode.id ? { ...n, data: { ...n.data, paramsText } } : n))
                          );
                          setSelectedNode((sn) => (sn ? { ...sn, data: { ...sn.data, paramsText } } : sn));
                        }}
                        rows={12}
                        style={{ width: "100%", fontFamily: "monospace" }}
                      />
                    ) : (
                      <div style={{ marginTop: 10, fontSize: 12, opacity: 0.75 }}>
                        Mode Simple : le JSON brut est masqué. Passe en <b>Expert</b> pour l’éditer.
                      </div>
                    )}
                  </div>

                  <div style={{ marginTop: 10, display: "flex", gap: 8, flexWrap: 'wrap' }}>
                    {selectedNode.data.op === 'block.use' ? (
                      <>
                        <button
                          onClick={() => {
                            const parsed = safeJsonParse<any>(selectedNode.data.paramsText || '{}');
                            const name = parsed.ok ? String(parsed.value?.name || parsed.value?.block || '').trim() : '';
                            if (!name) { setStatus('Block: params.name est vide'); return; }
                            openBlockEditor(name);
                          }}
                          title="Ouvre l'éditeur du block (macro)"
                        >
                          ✎ Edit block
                        </button>
                        <button
                          onClick={() => {
                            const ok = window.confirm('Déplier ce block.use inline dans le workflow ? (Undo disponible)');
                            if (!ok) return;
                            expandBlockUseInline(selectedNode.id);
                          }}
                          title="Remplace le node block.use par son sous-graphe (undoable)"
                        >
                          ⊞ Expand inline
                        </button>
                      </>
                    ) : null}
                    <button
                      onClick={() => {
                        setNodes((nds) => nds.filter((n) => n.id !== selectedNode.id));
                        setEdges((eds) => eds.filter((e) => e.source !== selectedNode.id && e.target !== selectedNode.id));
                        setSelectedNode(null);
                      }}
                    >
                      Supprimer node
                    </button>
                  </div>
                </div>
              ) : selectedEdge ? (
                <div>
                  <div style={{ fontSize: 12, opacity: 0.8 }}>
                    Edge <b>{selectedEdge.id}</b>
                  </div>
                  <div style={{ marginTop: 10 }}>
                    <div style={{ fontSize: 12, opacity: 0.7 }}>when</div>
                    <input
                      value={(selectedEdge.data as EdgeData)?.whenText ?? ""}
                      onChange={(e) => {
                        const whenText = e.target.value;
                        setEdges((eds) => eds.map((x) => (x.id === selectedEdge.id ? { ...x, data: { ...(x.data as any), whenText } } : x)));
                        setSelectedEdge((se) => (se ? { ...se, data: { ...(se.data as any), whenText } } : se));
                      }}
                      style={{ width: "100%" }}
                    />
                  </div>

                  <div style={{ marginTop: 10, display: "flex", gap: 8 }}>
                    <div style={{ flex: 1 }}>
                      <div style={{ fontSize: 12, opacity: 0.7 }}>src_port</div>
                      <input
                        value={(selectedEdge.data as EdgeData)?.srcPort ?? ""}
                        onChange={(e) => {
                          const srcPort = e.target.value;
                          setEdges((eds) => eds.map((x) => (x.id === selectedEdge.id ? { ...x, sourceHandle: srcPort || undefined, data: { ...(x.data as any), srcPort } } : x)));
                          setSelectedEdge((se) => (se ? { ...se, sourceHandle: srcPort || undefined, data: { ...(se.data as any), srcPort } } : se));
                        }}
                        style={{ width: "100%" }}
                      />
                    </div>
                    <div style={{ flex: 1 }}>
                      <div style={{ fontSize: 12, opacity: 0.7 }}>dst_port</div>
                      <input
                        value={(selectedEdge.data as EdgeData)?.dstPort ?? ""}
                        onChange={(e) => {
                          const dstPort = e.target.value;
                          setEdges((eds) => eds.map((x) => (x.id === selectedEdge.id ? { ...x, targetHandle: dstPort || undefined, data: { ...(x.data as any), dstPort } } : x)));
                          setSelectedEdge((se) => (se ? { ...se, targetHandle: dstPort || undefined, data: { ...(se.data as any), dstPort } } : se));
                        }}
                        style={{ width: "100%" }}
                      />
                    </div>
                  </div>

                  <div style={{ marginTop: 10 }}>
                    <div style={{ fontSize: 12, opacity: 0.7 }}>gate (JSON ou string)</div>
                    <textarea
                      value={(selectedEdge.data as EdgeData)?.gateText ?? ""}
                      onChange={(e) => {
                        const gateText = e.target.value;
                        setEdges((eds) => eds.map((x) => (x.id === selectedEdge.id ? { ...x, data: { ...(x.data as any), gateText } } : x)));
                        setSelectedEdge((se) => (se ? { ...se, data: { ...(se.data as any), gateText } } : se));
                      }}
                      rows={8}
                      style={{ width: "100%", fontFamily: "monospace" }}
                    />
                  </div>

                  <div style={{ marginTop: 8, display: "flex", gap: 8, flexWrap: "wrap" }}>
                    <button
                      onClick={() => {
                        const srcPort = (selectedEdge.data as any)?.srcPort || (selectedEdge as any).sourceHandle || 'out';
                        const dstPort = (selectedEdge.data as any)?.dstPort || (selectedEdge as any).targetHandle || 'in';
                        const sug = suggestedPortContract(selectedEdge.source, selectedEdge.target, srcPort, dstPort);
                        if (!sug) {
                          setStatus("Auto port_contract: aucun overlap de ports/schemas détecté (rien à faire)");
                          return;
                        }
                        setEdges((eds) =>
                          eds.map((x) =>
                            x.id === selectedEdge.id
                              ? { ...x, sourceHandle: sug.srcPort || (x as any).sourceHandle, targetHandle: sug.dstPort || (x as any).targetHandle, data: { ...(x.data as any), gateText: sug.gateText, srcPort: sug.srcPort, dstPort: sug.dstPort } }
                              : x
                          )
                        );
                        setSelectedEdge((se) =>
                          se ? { ...se, sourceHandle: sug.srcPort || (se as any).sourceHandle, targetHandle: sug.dstPort || (se as any).targetHandle, data: { ...(se.data as any), gateText: sug.gateText, srcPort: sug.srcPort, dstPort: sug.dstPort } } : se
                        );
                        setStatus("Gate port_contract appliquée (auto)");
                      }}
                      title="Ajoute une gate {type:port_contract} quand les ports/schemas sont compatibles"
                    >
                      Auto-gate port_contract
                    </button>

                    <button
                      onClick={() => {
                        setEdges((eds) =>
                          eds.map((x) =>
                            x.id === selectedEdge.id
                              ? { ...x, data: { ...(x.data as any), gateText: "" } }
                              : x
                          )
                        );
                        setSelectedEdge((se) => (se ? { ...se, data: { ...(se.data as any), gateText: "" } } : se));
                        setStatus("Gate effacée");
                      }}
                    >
                      Effacer gate
                    </button>
                  </div>

                  <button
                    style={{ marginTop: 10 }}
                    onClick={() => {
                      setEdges((eds) => eds.filter((e) => e.id !== selectedEdge.id));
                      setSelectedEdge(null);
                    }}
                  >
                    Supprimer edge
                  </button>
                </div>
              ) : (
                <div style={{ fontSize: 13, opacity: 0.8 }}>Sélectionne un node ou une edge dans le graphe.</div>
              )}
            </section>

            {suggestOpen ? (
              <div
                style={{
                  position: 'fixed',
                  inset: 0,
                  background: 'rgba(0,0,0,0.25)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  zIndex: 50,
                }}
                onClick={() => setSuggestOpen(false)}
              >
                <div
                  style={{
                    width: 860,
                    maxWidth: '92vw',
                    maxHeight: '86vh',
                    overflow: 'auto',
                    background: 'white',
                    borderRadius: 14,
                    padding: 14,
                    boxShadow: '0 20px 60px rgba(0,0,0,0.25)',
                  }}
                  onClick={(e) => e.stopPropagation()}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <div style={{ fontWeight: 800, fontSize: 16 }}>Suggest edges</div>
                    <button onClick={() => setSuggestOpen(false)}>✕</button>
                  </div>

                  <div style={{ marginTop: 10, display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                    <div style={{ fontSize: 12, opacity: 0.8 }}>Scope:</div>
                    <select value={suggestMode} onChange={(e) => setSuggestMode(e.target.value as any)}>
                      <option value="selected-source">From selected node</option>
                      <option value="selected-target">To selected node</option>
                      <option value="all">All pairs</option>
                    </select>
                    <div style={{ fontSize: 12, opacity: 0.7 }}>Selected: {selectedNode ? selectedNode.id : 'none'}</div>

                    <div style={{ marginLeft: 10, fontSize: 12, opacity: 0.8 }}>Mode:</div>
                    <label style={{ fontSize: 12, display: 'flex', gap: 6, alignItems: 'center' }}>
                      <input type="radio" name="suggestModeUi" checked={suggestUiMode === 'normal'} onChange={() => setSuggestUiMode('normal')} />
                      Normal
                    </label>
                    <label style={{ fontSize: 12, display: 'flex', gap: 6, alignItems: 'center' }}>
                      <input type="radio" name="suggestModeUi" checked={suggestUiMode === 'expert'} onChange={() => setSuggestUiMode('expert')} />
                      Expert
                    </label>
                    <div style={{ fontSize: 12, opacity: 0.75 }} title={suggestUiMode === 'normal' ? "En mode normal, aucune gate n'est ajoutée automatiquement." : "En mode expert, des gates port_contract peuvent être ajoutées automatiquement."}>
                      {suggestUiMode === 'normal' ? 'Normal: sans gates' : 'Expert: gates auto'}
                    </div>

                    <label style={{ marginLeft: 10, fontSize: 12, display: 'flex', gap: 6, alignItems: 'center' }} title="Nombre max de suggestions appliquées d'un coup (sécurité + undo)">
                      Apply limit
                      <input value={suggestApplyLimit} onChange={(e) => setSuggestApplyLimit(Math.max(1, parseInt(e.target.value || '1', 10) || 1))} style={{ width: 60 }} />
                    </label>
                    <label style={{ fontSize: 12, display: 'flex', gap: 6, alignItems: 'center' }} title="Affiche un aperçu (dry-run) des modifications avant application">
                      <input type="checkbox" checked={suggestShowPreview} onChange={(e) => setSuggestShowPreview(e.target.checked)} />
                      Preview
                    </label>

                    <label style={{ fontSize: 12, display: 'flex', gap: 6, alignItems: 'center' }} title="Affiche le diff détaillé (nodes/edges/gates) par suggestion">
                      <input type="checkbox" checked={suggestShowDiffDetails} onChange={(e) => setSuggestShowDiffDetails(e.target.checked)} />
                      Diff details
                    </label>

                    <div style={{ marginLeft: 10, fontSize: 12, opacity: 0.8 }}>Filtres:</div>
                    <label style={{ fontSize: 12, display: 'flex', gap: 6, alignItems: 'center' }}>
                      <input type="checkbox" checked={suggestDirectOnly} onChange={(e) => setSuggestDirectOnly(e.target.checked)} />
                      Direct only
                    </label>
                    <label style={{ fontSize: 12, display: 'flex', gap: 6, alignItems: 'center' }}>
                      Max chain
                      <select value={suggestMaxChain} onChange={(e) => setSuggestMaxChain(parseInt(e.target.value, 10) || 0)}>
                        <option value={0}>0</option>
                        <option value={1}>1</option>
                        <option value={2}>2</option>
                      </select>
                    </label>
                    <label style={{ fontSize: 12, display: 'flex', gap: 6, alignItems: 'center' }}>
                      Cat (dst)
                      <select value={suggestCategoryFilter} onChange={(e) => setSuggestCategoryFilter(e.target.value)}>
                        <option value="">(any)</option>
                        {Array.from(new Set(flowNodes.map((n) => String((n.data as any).category || 'Other')))).sort().map((c) => (
                          <option key={c} value={c}>{c}</option>
                        ))}
                      </select>
                    </label>
                  </div>

                  <div style={{ marginTop: 10, borderTop: '1px solid #eee', paddingTop: 10 }}>
                    {(() => {
                      const sugs = computeEdgeSuggestions(suggestMode, { directOnly: suggestDirectOnly, maxChain: suggestMaxChain, category: suggestCategoryFilter || null });
                      const shown = sugs.slice(0, 60);
                      return sugs.length ? (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
                          <div style={{ fontSize: 12, opacity: 0.75 }}>Suggestions: {sugs.length} (showing {shown.length})</div>
                          <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                            <button
                              onClick={() => {
                                const next = new Set<string>();
                                for (const s of shown) next.add(s.id);
                                setSuggestSelectedIds(next);
                              }}
                            >Tout sélectionner</button>
                            <button onClick={() => setSuggestSelectedIds(new Set())}>Vider</button>
                            <button
                              onClick={() => {
                                const expert = suggestUiMode === 'expert';
                                const selected = shown.filter((s) => suggestSelectedIds.has(s.id));
                                if (!selected.length) {
                                  setStatus('Aucune suggestion sélectionnée');
                                  return;
                                }
                                // Apply in score order + safety limit.
                                selected.sort((a, b) => b.score - a.score);
                                const limited = selected.slice(0, Math.max(1, suggestApplyLimit || 1));
                                const plan = planSuggestions(limited, expert);
                                if (suggestShowPreview) {
                                  const ok = window.confirm(`Dry-run: appliquer ${limited.length} suggestion(s) → +${plan.nodes} nodes, +${plan.edges} edges${expert ? `, +${plan.gates} gates` : ''}. Continuer ?`);
                                  if (!ok) return;
                                }
                                const { snapshot, report } = applyEdgeSuggestionsBatch(limited, expert);
                                if (!report.applied) {
                                  setStatus('Aucune suggestion appliquée (déjà appliquées ou invalides)');
                                  return;
                                }
                                hist.push(snapshot);
                                setSuggestOpen(false);
                                const msg = expert
                                  ? `Applied ${report.applied}/${limited.length} suggestions: +${report.nodesAdded} nodes, +${report.edgesAdded} edges, +${report.gatesAdded} gates (Undo disponible)`
                                  : `Applied ${report.applied}/${limited.length} suggestions: +${report.nodesAdded} nodes, +${report.edgesAdded} edges (sans gates) (Undo disponible)`;
                                setStatus(msg);
                              }}
                              title="Applique toutes les suggestions sélectionnées (avec transducers si nécessaires)"
                            >Appliquer sélection</button>
                          </div>
                        </div>

                        {suggestShowPreview ? (() => {
                          const expert = suggestUiMode === 'expert';
                          const selected = shown.filter((x) => suggestSelectedIds.has(x.id));
                          if (!selected.length) return null;
                          selected.sort((a, b) => b.score - a.score);
                          const limited = selected.slice(0, Math.max(1, suggestApplyLimit || 1));
                          const plan = planSuggestions(limited, expert);
                          const extra = Math.max(0, selected.length - limited.length);
                          return (
                            <div style={{ border: '1px dashed #ddd', borderRadius: 12, padding: 10, background: '#fff', fontSize: 12, opacity: 0.9 }}>
                              <div style={{ fontWeight: 700, marginBottom: 4 }}>Dry-run preview</div>
                              <div>Applying: <b>{limited.length}</b>{extra ? <span> (limit reached, +{extra} ignored)</span> : null}</div>
                              <div>Will add: <b>+{plan.nodes}</b> nodes, <b>+{plan.edges}</b> edges{expert ? <span>, <b>+{plan.gates}</b> gates</span> : <span>, <b>0</b> gates</span>}.</div>
                              <div style={{ marginTop: 4, opacity: 0.75 }}>Undo/Redo disponible après application.</div>
                            </div>
                          );
                        })() : null}

                        {shown.map((sug) => (
                          <div key={sug.id} style={{ border: '1px solid #eee', borderRadius: 12, padding: 10, background: '#fafafa' }}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
                              <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
                                <label style={{ display: 'flex', gap: 6, alignItems: 'center', fontSize: 12 }}>
                                  <input
                                    type="checkbox"
                                    checked={suggestSelectedIds.has(sug.id)}
                                    onChange={(e) => {
                                      setSuggestSelectedIds((prev) => {
                                        const next = new Set(prev);
                                        if (e.target.checked) next.add(sug.id);
                                        else next.delete(sug.id);
                                        return next;
                                      });
                                    }}
                                  />
                                  Select
                                </label>
                                <div style={{ fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace', fontSize: 12 }}>
                                  {sug.src}:{sug.srcPort} → {sug.dst}:{sug.dstPort}
                                {sug.chain.length ? (
                                  <span style={{ marginLeft: 8, opacity: 0.8 }}>via {sug.chain.join(' → ')}</span>
                                ) : (
                                  <span style={{ marginLeft: 8, opacity: 0.8 }}>(direct)</span>
                                )}
                                </div>
                              </div>
                              <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                                <div style={{ fontSize: 12, opacity: 0.7 }}>score {sug.score}</div>
                                <button onClick={() => { applyEdgeSuggestion(sug, suggestUiMode === 'expert'); setSuggestOpen(false); }}>Apply</button>
                              </div>
                            </div>

                            <div style={{ marginTop: 6, fontSize: 12, opacity: 0.8 }}>
                              <div><b>Reason</b>: {sug.explain}</div>
                              <div style={{ marginTop: 4 }}>
                                <span style={{ opacity: 0.75 }}>cats:</span> {sug.srcCat} → {sug.dstCat}
                                {sug.overlapSchemas?.length ? (
                                  <span style={{ marginLeft: 10 }}><span style={{ opacity: 0.75 }}>overlap:</span> {sug.overlapSchemas.slice(0, 8).join(', ')}</span>
                                ) : null}
                              {suggestShowDiffDetails ? (
  <div style={{ marginTop: 10, borderTop: '1px dashed #e5e7eb', paddingTop: 10, fontSize: 12 }}>
    {(() => {
      const expert = suggestUiMode === 'expert';
      const chain = sug.chain || [];
      const srcPort = sug.srcPort || 'out';
      const dstPort = sug.dstPort || 'in';
      const edgesDesc: string[] = [];
      if (!chain.length) {
        edgesDesc.push(`${sug.src}:${srcPort} → ${sug.dst}:${dstPort}`);
      } else {
        edgesDesc.push(`${sug.src}:${srcPort} → t1:in`);
        for (let i = 0; i < chain.length - 1; i++) edgesDesc.push(`t${i+1}:out → t${i+2}:in`);
        edgesDesc.push(`t${chain.length}:out → ${sug.dst}:${dstPort}`);
      }
      const p = planSuggestion(sug, expert);
      return (
        <>
          <div style={{ fontWeight: 800 }}>Diff preview</div>
          <div style={{ marginTop: 6, opacity: 0.85 }}>
            nodes: {chain.length ? <span>{chain.join(' → ')}</span> : <span>(none)</span>} · edges: <b>{p.edges}</b>{expert ? <> · gates≈<b>{p.gates}</b></> : <> · gates: (hidden)</>}
          </div>
          <div style={{ marginTop: 6 }}>
            <div style={{ opacity: 0.75, fontWeight: 700 }}>Edges</div>
            <ul style={{ margin: '4px 0 0 18px' }}>
              {edgesDesc.map((d, i) => <li key={i}><code>{d}</code></li>)}
            </ul>
          </div>
          <div style={{ marginTop: 6, opacity: 0.75 }}>
            {expert
              ? 'Expert: des gates port_contract peuvent être ajoutées (autoPortContract).'
              : 'Normal: pas de gates ; l’UI auto-wire les params lorsque possible.'}
          </div>
        </>
      );
    })()}
  </div>
) : null}
</div>
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div style={{ fontSize: 13, opacity: 0.8 }}>
                        Aucune suggestion trouvée. (Astuce: charge un catalog complet et vérifie que tes ops ont des ports.)
                      </div>
                    );
                    })()}
                  </div>
                </div>
              </div>
            ) : null}
          </>
        
) : view === "block" ? (
  <>
    <section style={{ marginBottom: 14 }}>
      <div style={{ fontWeight: 700, marginBottom: 6 }}>Éditeur de Block (macro)</div>
      <div style={{ fontSize: 12, opacity: 0.8, marginBottom: 8 }}>
        Tu édites le sous-graphe enregistré sous <code>{blockEdit?.name}</code>. Le run réel reste un graph d’ops : les blocks sont <b>dépliés</b> avant exécution.
      </div>
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
        <button onClick={saveBlockEditor} disabled={!blockEdit}>💾 Save block</button>
        <button onClick={cancelBlockEditor} disabled={!blockEdit}>↩ Cancel</button>
      </div>
    </section>

    <section style={{ marginBottom: 14 }}>
      <div style={{ fontWeight: 700, marginBottom: 6 }}>Palette (ops)</div>
      <div style={{ fontSize: 12, opacity: 0.8, marginBottom: 8 }}>
        Ajoute des ops atomiques au block. Tu peux aussi insérer <code>debug.tap</code> et <code>output.text</code>.
      </div>
      {catalog ? (
        <div>
          {opsByCategory.map(([cat, ops]) => {
            const st = styleForCategory(cat);
            return (
              <div key={cat} style={{ marginBottom: 12 }}>
                <div style={{ fontSize: 12, opacity: 0.8, marginBottom: 4 }}>
                  <span style={{ borderLeft: `6px solid ${st.color}`, paddingLeft: 8, fontWeight: 700 }}>{cat}</span>
                </div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                  {ops.map((op) => (
                    <button
                      key={op.name}
                      onClick={() => addOpNode(op.name)}
                      onMouseEnter={() => setHoverOp(op)}
                      onMouseLeave={() => setHoverOp(null)}
                      title={op.spec?.summary || (op.spec as any)?.description || op.ui?.help || op.name}
                      style={{ border: `2px ${st.borderStyle || "solid"} ${st.color}`, borderRadius: 10, padding: "6px 10px", background: "white" }}
                    >
                      {op.ui?.label ?? op.name}
                    </button>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div style={{ fontSize: 12, opacity: 0.8 }}>Charge un ui_catalog.json (ou lance blockbus up pour le catalog default).</div>
      )}
    </section>
  </>
) : view === "packs" ? (
          <>
            <section style={{ marginBottom: 14 }}>
              <div style={{ fontWeight: 700, marginBottom: 6 }}>Packs / Plugins (Studio)</div>
              <div style={{ fontSize: 12, opacity: 0.8, marginBottom: 8 }}>
                Vue “power user” : capabilities + provenance + entrypoints. Source: Dev API <code>/api/dev/packs</code>.
              </div>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
                <button onClick={loadPacksNow} disabled={packsLoading}>{packsLoading ? '⟳ Loading…' : '⟳ Refresh'}</button>
                <button onClick={() => setView('workflow')}>↩ Back to Workflow</button>
                <div style={{ marginLeft: 'auto', display: 'flex', gap: 8, alignItems: 'center' }}>
                  <input
                    value={packsQuery}
                    onChange={(e) => setPacksQuery(e.target.value)}
                    placeholder="search (dist/capability)"
                    style={{ width: 260 }}
                  />
                  <label style={{ fontSize: 12, display: 'flex', gap: 6, alignItems: 'center' }}>
                    <input type="checkbox" checked={packsShowAll} onChange={(e) => setPacksShowAll(e.target.checked)} />
                    show all
                  </label>
                </div>
              </div>
            </section>

            {(() => {
              const prov: Record<string, { ops: number; schemas: number }> = {};
              for (const op of (catalog?.ops || [])) {
                const d = (op as any)?.origin?.dist;
                if (!d) continue;
                if (!prov[d]) prov[d] = { ops: 0, schemas: 0 };
                prov[d].ops += 1;
              }
              for (const s of (catalog?.schemas || [])) {
                const obj = typeof s === 'string' ? null : (s as any);
                const d = obj?.origin?.dist;
                if (!d) continue;
                if (!prov[d]) prov[d] = { ops: 0, schemas: 0 };
                prov[d].schemas += 1;
              }

              const q = (packsQuery || '').trim().toLowerCase();
              const list = (packs || []).filter((p) => {
                if (!q) return true;
                const caps = (p.capabilities || []).join(' ').toLowerCase();
                return String(p.dist || '').toLowerCase().includes(q) || caps.includes(q);
              });

              const shown = packsShowAll ? list : list.slice(0, 50);

              if (!packsLoading && (!packs || !packs.length)) {
                return (
                  <div style={{ fontSize: 13, opacity: 0.8 }}>
                    Aucun pack listé. Assure-toi que la Dev API est démarrée depuis un environnement où les packs sont installés.
                  </div>
                );
              }

              return (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                  <div style={{ fontSize: 12, opacity: 0.75 }}>
                    Packs détectés: <b>{packs ? packs.length : 0}</b> — affichés: <b>{shown.length}</b>
                  </div>

                  {shown.map((p) => {
                    const pv = prov[p.dist] || { ops: 0, schemas: 0 };
                    const provides = p.provides || {};
                    const capList = p.capabilities || [];
                    const capPill = (c: string) => (
                      <span key={c} style={{ fontSize: 11, padding: '2px 8px', borderRadius: 999, border: '1px solid #e5e7eb', background: '#fff' }}>
                        {c}
                      </span>
                    );
                    const cmdEnable = `blockbus packs enable ${p.dist}`;
                    const cmdDisable = `blockbus packs disable ${p.dist}`;
                    return (
                      <div key={p.dist} style={{ border: '1px solid #e5e7eb', borderRadius: 12, padding: 10, background: '#fafafa' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
                          <div style={{ fontWeight: 800, fontSize: 13 }}>{p.dist}</div>
                          <div style={{ fontSize: 12, fontWeight: 800, color: p.enabled ? '#16a34a' : '#6b7280' }}>
                            {p.enabled ? 'enabled' : 'disabled'}
                          </div>
                        </div>

                        <div style={{ marginTop: 4, display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'baseline', fontSize: 12, opacity: 0.85 }}>
                          <span>{p.version ? <span>v{p.version}</span> : <span style={{ opacity: 0.6 }}>(no version)</span>}</span>
                          {p.homepage ? <span style={{ opacity: 0.8 }}>homepage: <code>{p.homepage}</code></span> : null}
                          <span style={{ opacity: 0.7 }}>
                            provenance: <b>{pv.ops}</b> ops, <b>{pv.schemas}</b> schemas
                          </span>
                        </div>

                        {capList.length ? (
                          <div style={{ marginTop: 8, display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                            {capList.map(capPill)}
                          </div>
                        ) : (
                          <div style={{ marginTop: 8, fontSize: 12, opacity: 0.6 }}>capabilities: (none declared)</div>
                        )}

                        <div style={{ marginTop: 8, fontSize: 12, opacity: 0.85 }}>
                          provides: {Object.keys(provides).length ? (
                            <span>{Object.entries(provides).map(([k,v]) => `${k}:${v ? 'yes' : 'no'}`).join(' · ')}</span>
                          ) : <span style={{ opacity: 0.6 }}>(none)</span>}
                        </div>

                        <div style={{ marginTop: 10, display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                          <button onClick={() => { try { navigator.clipboard.writeText(cmdEnable); } catch {} setStatus(`Copié: ${cmdEnable}`); }}>Copy enable</button>
                          <button onClick={() => { try { navigator.clipboard.writeText(cmdDisable); } catch {} setStatus(`Copié: ${cmdDisable}`); }}>Copy disable</button>
                          <button onClick={() => { try { navigator.clipboard.writeText(JSON.stringify(p, null, 2)); } catch {} setStatus('Pack JSON copié'); }}>Copy JSON</button>
                        </div>

                        {p.entrypoints_by_group ? (
                          <details style={{ marginTop: 10 }}>
                            <summary style={{ cursor: 'pointer', fontSize: 12, opacity: 0.85 }}>entrypoints</summary>
                            <div style={{ marginTop: 6, fontSize: 11, opacity: 0.8 }}>
                              {Object.entries(p.entrypoints_by_group).map(([g, names]) => (
                                <div key={g} style={{ marginTop: 4 }}>
                                  <code>{g}</code>: {Array.isArray(names) ? names.join(', ') : ''}
                                </div>
                              ))}
                            </div>
                          </details>
                        ) : null}
                      </div>
                    );
                  })}

                  {!packsShowAll && list.length > 50 ? (
                    <div style={{ fontSize: 12, opacity: 0.7 }}>Astuce : coche “show all” pour afficher plus.</div>
                  ) : null}
                </div>
              );
            })()}
          </>
) : view === "run" ? (
          <>
            <section style={{ marginBottom: 14 }}>
              <div style={{ fontWeight: 700, marginBottom: 6 }}>Run (DEV API)</div>
              <div style={{ fontSize: 12, opacity: 0.8, marginBottom: 8 }}>
                Optionnel : exécute le graphe via un petit serveur local. Démarre dans ton repo :
                <pre style={{ whiteSpace: "pre-wrap" }}>blockbus ui dev-api --path . --allow-run</pre>
              </div>

              <label style={{ display: "block", fontSize: 12, marginBottom: 6 }}>
                Dev API base URL
                <input
                  value={uiPrefs.dev?.apiBaseUrl || ""}
                  onChange={(e) => setUiPrefs((p) => ({ ...p, dev: { ...(p.dev || {}), apiBaseUrl: e.target.value } }))}
                  placeholder="(auto : même URL)"
                  style={{ width: "100%" }}
                />
              </label>

              <label style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 12, marginBottom: 6 }}>
                <input type="checkbox" checked={devArmed} onChange={(e) => setDevArmed(e.target.checked)} />
                DEV : je comprends que cela exécute du code localement
              </label>

              <label style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 12, marginBottom: 8 }}>
                <input type="checkbox" checked={devExportArtifacts} onChange={(e) => setDevExportArtifacts(e.target.checked)} />
                Exporter les artefacts dans <code>runs/&lt;run_id&gt;/</code> (si le serveur l’autorise)
              </label>

              <div style={{ fontSize: 12, opacity: 0.8, marginBottom: 6 }}>Input</div>
              <textarea
                value={devInputText}
                onChange={(e) => setDevInputText(e.target.value)}
                rows={4}
                placeholder="Texte d'entrée (sera écrit dans input.text)"
                style={{ width: "100%", fontFamily: "monospace" }}
              />

              <div style={{ marginTop: 8, display: "flex", gap: 8, flexWrap: "wrap" }}>
                <button onClick={devRunNow} disabled={!devArmed || devRunning}>
                  {devRunning ? "… Running" : "Run now"}
                </button>
              </div>
            </section>

            <section style={{ marginBottom: 14 }}>
  <div style={{ fontWeight: 700, marginBottom: 6 }}>Outputs Studio</div>
  <div style={{ fontSize: 12, opacity: 0.8, marginBottom: 8 }}>
    Explore les sorties du dernier run. Clique un champ JSON pour générer automatiquement un <code>transduce.extract</code>.
  </div>

  <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 8 }}>
    <button onClick={() => setOutputsTab('text')} disabled={outputsTab === 'text'}>Text</button>
    <button onClick={() => setOutputsTab('json')} disabled={outputsTab === 'json'}>JSON</button>
    <button onClick={() => setOutputsTab('table')} disabled={outputsTab === 'table'}>Table</button>
    <button onClick={() => setOutputsTab('messages')} disabled={outputsTab === 'messages'}>Messages</button>
    <button onClick={() => setOutputsTab('state')} disabled={outputsTab === 'state'}>State</button>

    <div style={{ marginLeft: "auto", display: "flex", gap: 8 }}>
      <button
        onClick={() => {
          try { navigator.clipboard.writeText(String(devLastOutput || devLastState?.output?.text || '')); } catch {}
          setStatus('Output texte copié');
        }}
        title="Copier output.text"
      >
        Copy text
      </button>
      <button
        onClick={() => {
          const v = (devLastState?.output && Object.prototype.hasOwnProperty.call(devLastState.output, 'json')) ? devLastState.output.json : devLastOutputJson;
          let s = '';
          try { s = JSON.stringify(v, null, 2); } catch { s = String(v); }
          try { navigator.clipboard.writeText(s); } catch {}
          setStatus('Output JSON copié');
        }}
        title="Copier output.json"
      >
        Copy JSON
      </button>
      <button
        onClick={() => {
          setDevLastOutput('');
          setDevLastOutputJson(null);
          setStudioPicked(null);
          setStatus('Outputs Studio: nettoyé (UI)');
        }}
        title="Nettoyer uniquement l'affichage UI (n'affecte pas le graph)."
      >
        Clear
      </button>
    </div>
  </div>

  {outputsTab === 'text' ? (
    <pre style={{ background: "#111827", color: "#e5e7eb", padding: 12, borderRadius: 12, overflow: "auto", maxHeight: 260, whiteSpace: 'pre-wrap' }}>
      {String(devLastOutput || devLastState?.output?.text || '')}
    </pre>
  ) : null}

  {outputsTab === 'json' ? (() => {
    const sel = (selectedMsgIdx !== null && messageEvents[selectedMsgIdx]) ? messageEvents[selectedMsgIdx] : null;
    const wire = sel?.message ?? null;
    const sch = wire ? messageSchema(wire) : '';
    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr', gap: 10 }}>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
          <div style={{ fontSize: 12, opacity: 0.8 }}>Source</div>
          <select value={jsonSource} onChange={(e) => setJsonSource(e.target.value as any)}>
            <option value="last_message">last message</option>
            <option value="state">state.output.json</option>
          </select>
          {jsonSource === 'last_message' ? (
            <>
              <div style={{ fontSize: 12, opacity: 0.8 }}>message</div>
              <select
                value={selectedMsgIdx ?? 0}
                onChange={(e) => { setSelectedMsgIdx(parseInt(e.target.value, 10) || 0); setStudioPicked(null); }}
              >
                {messageEvents.map((x, i) => {
                  const s = messageSchema(x.message);
                  return <option key={i} value={i}>{i+1}/{messageEvents.length} — {x.node_id} — {s || 'message'}</option>;
                })}
              </select>
              <div style={{ fontSize: 12, opacity: 0.7 }} title="Schéma du message sélectionné">{sch ? <code>{sch}</code> : <span>(no schema)</span>}</div>
            </>
          ) : null}
        </div>

        {jsonSource === 'state' ? (
          <div style={{ border: '1px solid #e5e7eb', borderRadius: 12, padding: 10 }}>
            <JsonTreeView
              value={(devLastState?.output && Object.prototype.hasOwnProperty.call(devLastState.output, 'json')) ? devLastState.output.json : devLastOutputJson}
              maxDepth={8}
            />
            <div style={{ fontSize: 12, opacity: 0.7, marginTop: 8 }}>
              Astuce : pour click-to-extract vers le graph, utilise la source <b>last message</b> (car <code>transduce.extract</code> opère sur Message M).
            </div>
          </div>
        ) : (
          <div style={{ border: '1px solid #e5e7eb', borderRadius: 12, padding: 10 }}>
            <JsonTreeView
              value={wire || {}}
              maxDepth={8}
              onPick={(path, value) => {
                setStudioPicked({ path, value, sourceNodeId: sel?.node_id ?? null, as: 'data.text/v1' });
              }}
            />
            {studioPicked ? (
              <div style={{ marginTop: 10, borderTop: '1px dashed #e5e7eb', paddingTop: 10 }}>
                <div style={{ fontSize: 12, opacity: 0.85 }}>
                  Pick: <code>{studioPicked.path || '(root)'}</code>
                </div>
                <div style={{ marginTop: 6, display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
                  <button onClick={() => studioInsertExtract('data.text/v1')}>Insert → output.text</button>
                  <button onClick={() => studioInsertExtract('data.json/v1')}>Insert → output.json</button>
                  <div style={{ fontSize: 12, opacity: 0.7 }} title="Node source du message sélectionné">
                    source node: <code>{studioPicked.sourceNodeId || '-'}</code>
                  </div>
                </div>
                <pre style={{ marginTop: 8, background: '#f9fafb', padding: 10, borderRadius: 10, overflow: 'auto', maxHeight: 160, fontSize: 11 }}>
                  {(() => {
                    try { return JSON.stringify(studioPicked.value, null, 2); } catch { return String(studioPicked.value); }
                  })()}
                </pre>
              </div>
            ) : (
              <div style={{ fontSize: 12, opacity: 0.7, marginTop: 8 }}>
                Clique une entrée dans l’arbre pour générer un extract.
              </div>
            )}
          </div>
        )}
      </div>
    );
  })() : null}

  {outputsTab === 'table' ? (() => {
    // Prefer state.output.json if it's table-like; otherwise try selected message data.json/v1
    const stateJson = (devLastState?.output && Object.prototype.hasOwnProperty.call(devLastState.output, 'json')) ? devLastState.output.json : devLastOutputJson;
    let rows: any = null;
    if (seemsTable(stateJson)) rows = stateJson;
    else if (selectedMsgIdx !== null && messageEvents[selectedMsgIdx]) {
      const w = messageEvents[selectedMsgIdx].message;
      if (w?.payload?.kind === 'structured' && String(w?.payload?.schema) === 'data.json/v1' && w?.payload?.value && typeof w.payload.value === 'object') {
        const v = (w.payload.value as any).value;
        if (seemsTable(v)) rows = v;
      }
    }
    return rows ? (
      <div style={{ border: '1px solid #e5e7eb', borderRadius: 12, padding: 10 }}>
        <TableView value={rows} />
      </div>
    ) : (
      <div style={{ fontSize: 12, opacity: 0.75 }}>
        Pas de table détectée. Astuce : un tableau = <code>Array&lt;Object&gt;</code> dans <code>output.json</code> ou un message <code>data.json/v1</code>.
      </div>
    );
  })() : null}

  {outputsTab === 'messages' ? (
    <div style={{ display: 'grid', gap: 8 }}>
      <div style={{ fontSize: 12, opacity: 0.8 }}>
        Messages tracés (kernel.message). Clique pour sélectionner puis va dans l’onglet JSON.
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 6, maxHeight: 280, overflow: 'auto', border: '1px solid #e5e7eb', borderRadius: 12, padding: 8 }}>
        {messageEvents.map((x, i) => {
          const s = messageSchema(x.message);
          const active = (selectedMsgIdx === i);
          return (
            <button
              key={i}
              onClick={() => { setSelectedMsgIdx(i); setOutputsTab('json'); setJsonSource('last_message'); }}
              style={{
                textAlign: 'left',
                border: '1px solid ' + (active ? '#2563eb' : '#e5e7eb'),
                background: active ? '#eff6ff' : 'white',
                borderRadius: 10,
                padding: 8,
                cursor: 'pointer'
              }}
              title={`node=${x.node_id} schema=${s}`}
            >
              <div style={{ fontSize: 12, fontWeight: 800 }}>{i+1}/{messageEvents.length} — {x.node_id}</div>
              <div style={{ fontSize: 12, opacity: 0.75 }}>{s || 'message'}</div>
            </button>
          );
        })}
      </div>
    </div>
  ) : null}

  {outputsTab === 'state' ? (
    <pre style={{ background: "#0b1020", color: "#e5e7eb", padding: 12, borderRadius: 12, overflow: "auto", maxHeight: 320 }}>
      {JSON.stringify(devLastState ?? {}, null, 2)}
    </pre>
  ) : null}
</section>

{devLastIssues && devLastIssues.length ? (
              <section style={{ marginBottom: 14 }}>
                <div style={{ fontWeight: 700, marginBottom: 6 }}>Préflight (issues)</div>
                <div style={{ fontSize: 12, opacity: 0.8, marginBottom: 8 }}>
                  Le runtime refuse d’exécuter si des erreurs sont présentes (fail-safe). Les warnings n’empêchent pas l’exécution.
                </div>
                <div style={{ display: 'grid', gap: 6 }}>
                  {devLastIssues.map((it: any, idx: number) => (
                    <div key={idx} style={{ border: '1px solid #e5e7eb', borderRadius: 10, padding: 10 }}>
                      <div style={{ fontSize: 12, fontWeight: 700 }}>
                        [{String(it?.severity || 'warn')}] {String(it?.code || 'ISSUE')}
                      </div>
                      <div style={{ fontSize: 12, marginTop: 4 }}>{String(it?.message || '')}</div>
                      {it?.data ? (
                        <pre style={{ marginTop: 6, fontSize: 11, background: '#f9fafb', padding: 10, borderRadius: 10, overflow: 'auto', maxHeight: 140 }}>
                          {JSON.stringify(it.data, null, 2)}
                        </pre>
                      ) : null}
                    </div>
                  ))}
                </div>
              </section>
            ) : null}

            <section style={{ marginBottom: 14 }}>
              <div style={{ fontWeight: 700, marginBottom: 6 }}>Viewer d’exécution</div>
              <div style={{ fontSize: 12, opacity: 0.8, marginBottom: 8 }}>
                Charge un <code>events.ndjson</code> (exporté par <code>blockbus graph run --export --events ...</code>) et rejoue-le.
              </div>
              <label style={{ display: "block" }}>
                Charger events.ndjson
                <input type="file" accept=".ndjson,.json,.txt" onChange={(e) => loadEventsFile(e.target.files?.[0] ?? null)} />
              </label>
            </section>

            {runEvents.length ? (
              <>
                <section style={{ marginBottom: 14 }}>
                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                    <button onClick={() => setRunIndex((i) => Math.max(0, i - 1))} disabled={runIndex <= 0}>
                      ◀ Step
                    </button>
                    <button
                      onClick={() => {
                        if (!runEvents.length) return;
                        setRunPlaying((p) => !p);
                      }}
                    >
                      {runPlaying ? "⏸ Pause" : "▶ Play"}
                    </button>
                    <button
                      onClick={() => setRunIndex((i) => Math.min(runEvents.length - 1, i + 1))}
                      disabled={runIndex >= runEvents.length - 1}
                    >
                      Step ▶
                    </button>
                    <button onClick={() => setRunIndex(runEvents.length - 1)} disabled={!runEvents.length}>
                      ⤓ Fin
                    </button>
                  </div>

                  <div style={{ marginTop: 10 }}>
                    <input
                      type="range"
                      min={0}
                      max={Math.max(0, runEvents.length - 1)}
                      value={runIndex}
                      onChange={(e) => {
                        setRunPlaying(false);
                        setRunIndex(Number(e.target.value));
                      }}
                      style={{ width: "100%" }}
                    />
                    <div style={{ fontSize: 12, opacity: 0.8, marginTop: 4 }}>
                      event {runIndex + 1} / {runEvents.length} — active node: <b>{runHighlight.activeNodeId ?? "-"}</b>
                    </div>
                  </div>
                </section>

                <section style={{ marginBottom: 14 }}>
  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
    <div>
      <div style={{ fontWeight: 700, marginBottom: 6 }}>Timeline (navigable)</div>
      <div style={{ fontSize: 12, opacity: 0.8 }}>
        Clique un event pour sauter à l’index et surligner le node/edge concerné.
      </div>
    </div>
    <button onClick={() => setRunListOpen((v) => !v)}>{runListOpen ? '▾' : '▸'}</button>
  </div>

  {runListOpen ? (
    <>
      <div style={{ marginTop: 8, display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
        <input
          value={runFilter}
          onChange={(e) => setRunFilter(e.target.value)}
          placeholder="filter (texte)"
          style={{ flex: '1 1 240px' }}
        />
        <select value={runTypeFilter} onChange={(e) => setRunTypeFilter(e.target.value)} style={{ flex: '0 0 200px' }}>
          <option value="">(all types)</option>
          {Array.from(new Set((runEvents || []).map((e: any) => String(e?.type || '')).filter(Boolean))).sort().map((t: string) => (
            <option key={t} value={t}>{t}</option>
          ))}
        </select>
        <button onClick={() => { setRunFilter(''); setRunTypeFilter(''); }}>Clear filters</button>
      </div>

      <div style={{ marginTop: 10, border: '1px solid #e5e7eb', borderRadius: 12, overflow: 'auto', maxHeight: 260 }}>
        {(() => {
          const items: Array<{ i: number; ev: any; label: string }> = [];
          for (let i = 0; i < runEvents.length; i++) {
            const ev = runEvents[i];
            const label = eventShortLabel(ev);
            if (runTypeFilter && String(ev?.type || '') !== runTypeFilter) continue;
            if (runFilter && !label.toLowerCase().includes(runFilter.toLowerCase())) continue;
            items.push({ i, ev, label });
            if (items.length > 800) break;
          }
          return items.map((it) => {
            const active = it.i === runIndex;
            return (
              <div
                key={it.i}
                onClick={() => { setRunPlaying(false); setRunIndex(it.i); }}
                style={{
                  cursor: 'pointer',
                  padding: '6px 10px',
                  borderBottom: '1px solid #f3f4f6',
                  background: active ? '#eff6ff' : 'white',
                  fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace',
                  fontSize: 12,
                  display: 'flex',
                  gap: 10,
                  alignItems: 'baseline'
                }}
                title={JSON.stringify(it.ev).slice(0, 700)}
              >
                <div style={{ width: 70, opacity: 0.7 }}>#{it.i}</div>
                <div style={{ flex: 1 }}>{it.label}</div>
              </div>
            );
          });
        })()}
      </div>
      <div style={{ fontSize: 11, opacity: 0.7, marginTop: 6 }}>
        Note : liste limitée à 800 items pour rester fluide (filtre conseillé sur gros runs).
      </div>
    </>
  ) : null}
</section>
<section style={{ marginBottom: 14 }}>
                  <div style={{ fontWeight: 700, marginBottom: 6 }}>Event courant</div>
                  <pre style={{ background: "#0b1020", color: "#e5e7eb", padding: 12, borderRadius: 12, overflow: "auto", maxHeight: 220 }}>
                    {JSON.stringify(runEvents[runIndex] ?? {}, null, 2)}
                  </pre>
                </section>

                {runHighlight.lastMessage ? (
                  <section style={{ marginBottom: 14 }}>
                    <div style={{ fontWeight: 700, marginBottom: 6 }}>Dernier message</div>
                    <pre style={{ background: "#111827", color: "#e5e7eb", padding: 12, borderRadius: 12, overflow: "auto", maxHeight: 160 }}>
                      {JSON.stringify(runHighlight.lastMessage, null, 2)}
                    </pre>
                  </section>
                ) : null}

                {(() => {
                  const taps = (runEvents || []).filter((e) => e?.type === "debug.tap");
                  if (!taps.length) return null;
                  return (
                    <section style={{ marginBottom: 14 }}>
                      <div style={{ fontWeight: 700, marginBottom: 6 }}>Taps (debug.tap)</div>
                      <div style={{ fontSize: 12, opacity: 0.8, marginBottom: 8 }}>
                        Insère des nodes <code>debug.tap</code> dans le graph pour inspecter sans casser le flux.
                      </div>
                      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                        {taps.map((t: any, i: number) => (
                          <div key={i} style={{ border: "1px solid #eee", borderRadius: 12, padding: 10 }}>
                            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                              <div style={{ fontWeight: 800 }}>{String(t.label || "tap")}</div>
                              <button
                                onClick={() => {
                                  const s = String(t.excerpt || "");
                                  try {
                                    navigator.clipboard.writeText(s);
                                  } catch {}
                                  setStatus("Tap copié");
                                }}
                              >
                                Copier
                              </button>
                            </div>
                            <div style={{ fontSize: 12, opacity: 0.75, marginTop: 4 }}>
                              select: <code>{String(t.select || "")}</code> — show: <code>{String(t.show || "")}</code>
                            </div>
                            <pre
                              style={{
                                marginTop: 8,
                                background: "#0b1020",
                                color: "#e5e7eb",
                                padding: 10,
                                borderRadius: 12,
                                overflow: "auto",
                                maxHeight: 220,
                                whiteSpace: "pre-wrap",
                              }}
                            >
                              {String(t.excerpt || "")}
                            </pre>
                          </div>
                        ))}
                      </div>
                    </section>
                  );
                })()}</>
            ) : (
              <div style={{ fontSize: 13, opacity: 0.8 }}>
                Aucun event chargé. Lance un run avec export d’events, par exemple :
                <pre style={{ whiteSpace: "pre-wrap" }}>
                  blockbus graph run --path . --graph graph.json --export --run-id &lt;run_id&gt;
                </pre>
              </div>
            )}
          </>
        ) : (
          <>
            <section style={{ marginBottom: 14 }}>
              <div style={{ fontWeight: 700, marginBottom: 6 }}>Paramètres projet</div>
              <div style={{ fontSize: 12, opacity: 0.8 }}>
                Ces paramètres sont exportables en <code>blockbus.toml.snippet</code> ou en commandes CLI. L’UI ne modifie pas ton
                projet automatiquement.
              </div>
              <div style={{ marginTop: 10, display: "flex", gap: 8, flexWrap: "wrap" }}>
                <button onClick={exportProjectSettings}>Exporter settings</button>
                <button onClick={exportLlmCommands}>Exporter commandes LLM</button>
              </div>
            </section>

            <section style={{ marginBottom: 14 }}>
              <div style={{ fontWeight: 700, marginBottom: 6 }}>Dev (UI)</div>
              <div style={{ fontSize: 12, opacity: 0.8, marginBottom: 8 }}>
                Optionnel : pour exécuter directement depuis l’UI, démarre <code>blockbus ui dev-api</code> localement.
              </div>
              <label style={{ display: "block", fontSize: 12, marginBottom: 6 }}>
                Dev API base URL
                <input
                  value={uiPrefs.dev?.apiBaseUrl || ""}
                  onChange={(e) => setUiPrefs((p) => ({ ...p, dev: { ...(p.dev || {}), apiBaseUrl: e.target.value } }))}
                  placeholder="(auto : même URL)"
                  style={{ width: "100%" }}
                />
              </label>
              <label style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 12 }}>
                <input
                  type="checkbox"
                  checked={uiPrefs.dev?.autoPortContract ?? true}
                  onChange={(e) => setUiPrefs((p) => ({ ...p, dev: { ...(p.dev || {}), autoPortContract: e.target.checked } }))}
                />
                Auto-ajouter une gate <code>port_contract</code> lors de la création d’une edge (si ports compatibles)
              </label>

              <label style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 12, marginTop: 6 }}>
                <input
                  type="checkbox"
                  checked={uiPrefs.dev?.autoWire ?? true}
                  onChange={(e) => setUiPrefs((p) => ({ ...p, dev: { ...(p.dev || {}), autoWire: e.target.checked } }))}
                />
                Auto-wire (best-effort) : préremplir <code>out</code>/<code>from_env</code>/<code>user_prompt</code> lors des connexions
              </label>

              <label style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 12, marginTop: 6 }}>
                <input
                  type="checkbox"
                  checked={uiPrefs.dev?.suggestTransducers ?? true}
                  onChange={(e) => setUiPrefs((p) => ({ ...p, dev: { ...(p.dev || {}), suggestTransducers: e.target.checked } }))}
                />
                Suggérer l’insertion d’un <code>transducer</code> si ports incompatibles (1-hop)
              </label>
            </section>

            <section style={{ marginBottom: 14 }}>
              <div style={{ fontWeight: 700, marginBottom: 6 }}>LLM profiles</div>
              <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                <div style={{ fontSize: 12, opacity: 0.8 }}>Défaut</div>
                <select
                  value={uiPrefs.project.llm.default}
                  onChange={(e) => setUiPrefs((p) => ({ ...p, project: { ...p.project, llm: { ...p.project.llm, default: e.target.value } } }))}
                >
                  {Object.keys(uiPrefs.project.llm.profiles).map((k) => (
                    <option key={k} value={k}>
                      llm.{k}
                    </option>
                  ))}
                </select>
                <button
                  onClick={() => {
                    const name = (window.prompt("Nom du profil (ex: router)") || "").trim();
                    if (!name) return;
                    setUiPrefs((p) => {
                      if (p.project.llm.profiles[name]) return p;
                      return {
                        ...p,
                        project: {
                          ...p.project,
                          llm: {
                            ...p.project.llm,
                            profiles: {
                              ...p.project.llm.profiles,
                              [name]: { name, provider: "openai", model: "gpt-4.1" },
                            },
                          },
                        },
                      };
                    });
                  }}
                >
                  +
                </button>
              </div>

              <div style={{ marginTop: 10, display: "flex", flexDirection: "column", gap: 10 }}>
                {Object.entries(uiPrefs.project.llm.profiles).map(([name, prof]) => (
                  <div key={name} style={{ border: "1px solid #eee", borderRadius: 10, padding: 10 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <div style={{ fontWeight: 700 }}>llm.{name}</div>
                      {name !== "main" ? (
                        <button
                          onClick={() => {
                            const ok = window.confirm(`Supprimer llm.${name} ?`);
                            if (!ok) return;
                            setUiPrefs((p) => {
                              const np = { ...p.project.llm.profiles };
                              delete np[name];
                              const def = p.project.llm.default === name ? "main" : p.project.llm.default;
                              return { ...p, project: { ...p.project, llm: { ...p.project.llm, profiles: np, default: def } } };
                            });
                          }}
                        >
                          🗑
                        </button>
                      ) : null}
                    </div>
                    <div style={{ marginTop: 8, display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
                      <label style={{ fontSize: 12 }}>
                        provider
                        <input
                          value={prof.provider}
                          onChange={(e) =>
                            setUiPrefs((p) => ({
                              ...p,
                              project: {
                                ...p.project,
                                llm: {
                                  ...p.project.llm,
                                  profiles: { ...p.project.llm.profiles, [name]: { ...prof, provider: e.target.value } },
                                },
                              },
                            }))
                          }
                          style={{ width: "100%" }}
                        />
                      </label>
                      <label style={{ fontSize: 12 }}>
                        model
                        <input
                          value={prof.model}
                          onChange={(e) =>
                            setUiPrefs((p) => ({
                              ...p,
                              project: {
                                ...p.project,
                                llm: {
                                  ...p.project.llm,
                                  profiles: { ...p.project.llm.profiles, [name]: { ...prof, model: e.target.value } },
                                },
                              },
                            }))
                          }
                          style={{ width: "100%" }}
                        />
                      </label>
                      <label style={{ fontSize: 12 }}>
                        base_url
                        <input
                          value={prof.base_url || ""}
                          onChange={(e) =>
                            setUiPrefs((p) => ({
                              ...p,
                              project: {
                                ...p.project,
                                llm: {
                                  ...p.project.llm,
                                  profiles: { ...p.project.llm.profiles, [name]: { ...prof, base_url: e.target.value } },
                                },
                              },
                            }))
                          }
                          style={{ width: "100%" }}
                        />
                      </label>
                      <label style={{ fontSize: 12 }}>
                        api_key_env
                        <input
                          value={prof.api_key_env || ""}
                          onChange={(e) =>
                            setUiPrefs((p) => ({
                              ...p,
                              project: {
                                ...p.project,
                                llm: {
                                  ...p.project.llm,
                                  profiles: { ...p.project.llm.profiles, [name]: { ...prof, api_key_env: e.target.value } },
                                },
                              },
                            }))
                          }
                          style={{ width: "100%" }}
                        />
                      </label>
                    </div>
                  </div>
                ))}
              </div>
            </section>

            <section style={{ marginBottom: 14 }}>
              <div style={{ fontWeight: 700, marginBottom: 6 }}>Tools profiles</div>
              <div style={{ fontSize: 12, opacity: 0.8, marginBottom: 8 }}>
                Un <b>profil</b> associe un nom stable (ex: <code>web_search_default</code>) à un tool (<code>tools.call</code>) + un <code>state</code>
                (config projet). Dans un node <code>tools.call</code>, tu peux utiliser <code>{'{"profile": "..."}'}</code> au lieu de <code>{'{"name": "..."}'}</code>.
              </div>

              <label style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 12, marginBottom: 10 }}>
                <input type="checkbox" checked={toolsArmed} onChange={(e) => setToolsArmed(e.target.checked)} />
                Je confirme que je modifie la configuration des tools (profils / state)
              </label>

              <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 10 }}>
                <button
                  disabled={!toolsArmed}
                  onClick={() => {
                    const name = (window.prompt("Nom du profil (ex: web_search_default)") || "").trim();
                    if (!name) return;
                    const tool = (availableTools[0] || "").trim();
                    setUiPrefs((p) => {
                      const profiles = { ...(p.project.tools?.profiles || {}) } as any;
                      if (profiles[name]) return p;
                      profiles[name] = { name, tool, state: {} };
                      return { ...p, project: { ...p.project, tools: { profiles } } };
                    });
                    setToolProfileDrafts((d) => ({ ...d, [name]: "{}" }));
                  }}
                >
                  + profil
                </button>
              </div>

              {Object.keys(uiPrefs.project.tools?.profiles || {}).length ? (
                <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  {Object.entries(uiPrefs.project.tools?.profiles || {}).map(([pname, prof]) => {
                    const draft = toolProfileDrafts[pname] ?? JSON.stringify((prof as any).state ?? {}, null, 2);
                    const parsed = safeJsonParse<any>(draft);
                    return (
                      <div key={pname} style={{ border: "1px solid #eee", borderRadius: 10, padding: 10 }}>
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                          <div style={{ fontWeight: 700 }}>{pname}</div>
                          <button
                            disabled={!toolsArmed}
                            onClick={() => {
                              const ok = window.confirm(`Supprimer le profil ${pname} ?`);
                              if (!ok) return;
                              setUiPrefs((p) => {
                                const profiles = { ...(p.project.tools?.profiles || {}) } as any;
                                delete profiles[pname];
                                return { ...p, project: { ...p.project, tools: { profiles } } };
                              });
                              setToolProfileDrafts((d) => {
                                const nd = { ...d };
                                delete nd[pname];
                                return nd;
                              });
                            }}
                          >
                            🗑
                          </button>
                        </div>

                        <div style={{ marginTop: 8, display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
                          <label style={{ fontSize: 12 }}>
                            tool
                            <select
                              disabled={!toolsArmed}
                              value={(prof as any).tool || ""}
                              onChange={(e) => {
                                const tool = e.target.value;
                                setUiPrefs((p) => {
                                  const profiles = { ...(p.project.tools?.profiles || {}) } as any;
                                  profiles[pname] = { ...(profiles[pname] || {}), name: pname, tool };
                                  return { ...p, project: { ...p.project, tools: { profiles } } };
                                });
                              }}
                              style={{ width: "100%" }}
                            >
                              {availableTools.map((t) => (
                                <option key={t} value={t}>
                                  {t}
                                </option>
                              ))}
                            </select>
                          </label>
                          <div style={{ fontSize: 12, opacity: 0.8 }}>
                            state (JSON)
                            <div style={{ fontSize: 11, opacity: 0.7, marginTop: 4 }}>
                              Appliqué en <i>defaults</i> (profil) puis surchargé par <code>args</code> du node.
                            </div>
                          </div>
                        </div>

                        <textarea
                          value={draft}
                          disabled={!toolsArmed}
                          onChange={(e) => setToolProfileDrafts((d) => ({ ...d, [pname]: e.target.value }))}
                          rows={6}
                          style={{ width: "100%", fontFamily: "monospace", marginTop: 8 }}
                        />
                        {!parsed.ok ? (
                          <div style={{ marginTop: 6, fontSize: 12, opacity: 0.8 }}>⚠️ JSON invalide: {parsed.error}</div>
                        ) : null}
                        <div style={{ marginTop: 8, display: "flex", gap: 8, flexWrap: "wrap" }}>
                          <button
                            disabled={!toolsArmed || !parsed.ok}
                            onClick={() => {
                              if (!parsed.ok) return;
                              const prev = (prof as any).state ?? {};
                              const next = parsed.value ?? {};
                              const diffs = diffJsonPaths(prev, next);
                              const preview = diffs.slice(0, 20).join("\n");
                              const more = diffs.length > 20 ? `\n… +${diffs.length - 20} autres` : "";
                              const ok = window.confirm(
                                `Appliquer state sur le profil '${pname}' ?\n\nChangements détectés (${diffs.length}):\n${preview}${more}`
                              );
                              if (!ok) return;
                              setUiPrefs((p) => {
                                const profiles = { ...(p.project.tools?.profiles || {}) } as any;
                                profiles[pname] = { ...(profiles[pname] || {}), name: pname, tool: (prof as any).tool, state: parsed.value };
                                return { ...p, project: { ...p.project, tools: { profiles } } };
                              });
                              setStatus(`Profil ${pname} mis à jour`);
                            }}
                          >
                            Appliquer state
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <div style={{ fontSize: 12, opacity: 0.75 }}>Aucun profil tool défini.</div>
              )}
            </section>

            <section>
              <div style={{ fontWeight: 700, marginBottom: 6 }}>Variables</div>
              <div style={{ fontSize: 12, opacity: 0.8, marginBottom: 8 }}>
                Paires clé/valeur exportables. Utilise-les ensuite dans tes circuits (templates) selon la convention de ton projet.
              </div>
              <button
                onClick={() => {
                  const k = (window.prompt("Nom de variable") || "").trim();
                  if (!k) return;
                  const v = window.prompt("Valeur") ?? "";
                  setUiPrefs((p) => ({ ...p, project: { ...p.project, vars: { ...p.project.vars, [k]: v } } }));
                }}
              >
                + variable
              </button>
              <div style={{ marginTop: 10, display: "flex", flexDirection: "column", gap: 8 }}>
                {Object.entries(uiPrefs.project.vars).map(([k, v]) => (
                  <div key={k} style={{ display: "flex", gap: 8, alignItems: "center" }}>
                    <code style={{ minWidth: 90 }}>{k}</code>
                    <input
                      value={v}
                      onChange={(e) => setUiPrefs((p) => ({ ...p, project: { ...p.project, vars: { ...p.project.vars, [k]: e.target.value } } }))}
                      style={{ flex: 1 }}
                    />
                    <button
                      onClick={() => {
                        const ok = window.confirm(`Supprimer variable ${k} ?`);
                        if (!ok) return;
                        setUiPrefs((p) => {
                          const nv = { ...p.project.vars };
                          delete nv[k];
                          return { ...p, project: { ...p.project, vars: nv } };
                        });
                      }}
                    >
                      🗑
                    </button>
                  </div>
                ))}
              </div>
            </section>
          </>
        )}

        <div style={{ marginTop: 14, whiteSpace: "pre-wrap", fontSize: 12, opacity: 0.85 }}>{status}</div>
      </div>

      <div style={{ flex: 1 }}>
        {view === "settings" ? (
          <div style={{ padding: 24 }}>
                      <h2 style={{ marginTop: 0 }}>Paramètres projet</h2>
                      <p style={{ maxWidth: 760, opacity: 0.85 }}>
                        Cette page sert à préparer les paramètres du projet (profils LLM, variables). L’UI n’écrit pas dans ton repo. Elle exporte
                        des fichiers et des commandes.
                      </p>
                      <pre style={{ background: "#0b1020", color: "#e5e7eb", padding: 14, borderRadius: 12, maxWidth: 900, overflow: "auto" }}>
                        {projectTomlSnippet}
                      </pre>
                    </div>

        ) : (
          <ReactFlow
            nodes={flowNodes}
            edges={flowEdges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            nodeTypes={nodeTypes}
            onConnect={onConnect}
            onInit={(inst) => (rf.current = inst)}
            onNodeClick={(_, n) => {
              setSelectedNode(n);
              setSelectedEdge(null);
            }}
            onEdgeClick={(_, e) => {
              setSelectedEdge(e);
              setSelectedNode(null);
            }}
            fitView
          >
            <Background />
            <Controls />
            <MiniMap />
          </ReactFlow>
        )}
      </div>
    </div>
  );
}
