export type Gate = Record<string, any> | string | null;

export interface OriginRef {
  dist: string;
  group?: string;
  ep_name?: string;
}

export interface WireNode {
  id: string;
  op: string;
  params: Record<string, any>;
}

export interface WireEdge {
  src: string;
  dst: string;
  when?: string | null;
  gate?: Gate;
  src_port?: string | null;
  dst_port?: string | null;
}

export interface WireGraph {
  version: number;
  entry: string;
  nodes: WireNode[];
  edges: WireEdge[];
}

export interface Layout {
  version: 1;
  nodes: Record<string, { x: number; y: number }>;
}



export interface BlockPortRef {
  name: string;
  node: string;
  port: string;
}

export interface BlockDef {
  version: 1;
  name: string;
  graph: WireGraph;
  layout?: Layout;
  io: {
    inputs: BlockPortRef[];
    outputs: BlockPortRef[];
  };
}

export type BlockRegistry = Record<string, BlockDef>;
export interface CatalogOp {
  name: string;
  // v28-D1: provenance
  origin_kind?: string;
  origin?: OriginRef;
  spec?: {
    inputs_schema?: any;
    outputs_schema?: any;
    in_ports?: Record<string, any>;
    out_ports?: Record<string, any>;
    summary?: string;
    description?: string; // legacy/compat

  };
  ui?: {
    label?: string;
    category?: string;
    icon?: string;
    color?: string;
    help?: string;
    reset_keys?: string[];
  };
}

export interface UiCatalog {
  version?: number;
  catalog_version?: number;
  ops: CatalogOp[];
  tools?: CatalogTool[];
  // v28-D1: schemas are exported as objects with provenance
  schemas?: Array<string | { uri: string; origin?: OriginRef }>;
  ui_errors?: any[];
}

// Dev API: packs
export interface DevPackInfo {
  dist: string;
  enabled: boolean;
  version?: string;
  homepage?: string;
  capabilities?: string[];
  provides?: Record<string, any>;
  pack_ids?: string[];
  entrypoints_by_group?: Record<string, string[]>;
}

export interface DevPacksResponse {
  ok: boolean;
  packs?: DevPackInfo[];
  error?: string;
  details?: any;
}

// Dev API: blocks
export interface DevBlocksResponse {
  ok: boolean;
  blocks?: BlockRegistry;
  write_enabled?: boolean;
  error?: string;
  details?: any;
}

export interface CatalogTool {
  name: string;
  provider?: string;
  // ToolSpec payload (structured data for tool.spec/v1). Optional.
  spec?: any;
}

export interface CategoryStyle {
  color: string;
  borderStyle?: "solid" | "dashed" | "dotted";
}

export interface LlmProfile {
  name: string; // without "llm." prefix
  provider: string;
  model: string;
  base_url?: string;
  api_key_env?: string;
  temperature?: number;
  max_output_tokens?: number;
  system?: string;
  json_mode_default?: boolean;
}

export interface ProjectSettings {
  version: 1;
  llm: {
    default: string; // profile name
    profiles: Record<string, LlmProfile>;
  };
  vars: Record<string, string>;
  tools?: {
    profiles: Record<string, ToolProfile>;
  };
}

export interface ToolProfile {
  name: string;
  tool: string;
  state?: Record<string, any>;
}

export interface UiPrefs {
  version: 1;
  categoryStyles: Record<string, CategoryStyle>;
  project: ProjectSettings;
  editor?: {
    nodeMode?: "simple" | "expert";
  };
  dev?: {
    apiBaseUrl?: string;
    autoPortContract?: boolean;
    autoWire?: boolean;
    suggestTransducers?: boolean;
  };
}
