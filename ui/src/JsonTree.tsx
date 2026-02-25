import React, { useMemo, useState } from "react";

export type JsonPath = string;

function isPlainObject(v: any): v is Record<string, any> {
  return v && typeof v === "object" && !Array.isArray(v);
}

function joinPath(base: string, seg: string): string {
  if (!base) return seg;
  if (seg.startsWith("[")) return `${base}${seg}`;
  return `${base}.${seg}`;
}

function previewScalar(v: any): string {
  if (v === null) return "null";
  if (v === undefined) return "undefined";
  if (typeof v === "string") return v.length > 80 ? v.slice(0, 80) + "…" : v;
  if (typeof v === "number" || typeof v === "boolean") return String(v);
  if (Array.isArray(v)) return `Array(${v.length})`;
  if (isPlainObject(v)) return `Object(${Object.keys(v).length})`;
  try {
    return JSON.stringify(v);
  } catch {
    return String(v);
  }
}

export function JsonTreeView(props: {
  value: any;
  basePath?: string;
  maxDepth?: number;
  onPick?: (path: JsonPath, value: any) => void;
}) {
  const { value, basePath = "", maxDepth = 7, onPick } = props;
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});

  const rootLabel = useMemo(() => {
    if (Array.isArray(value)) return `root: Array(${value.length})`;
    if (isPlainObject(value)) return `root: Object(${Object.keys(value).length})`;
    return "root";
  }, [value]);

  const toggle = (path: string) => setExpanded((p) => ({ ...p, [path]: !p[path] }));

  const renderNode = (v: any, path: string, depth: number, label: string) => {
    const id = path || "(root)";
    const canExpand = (Array.isArray(v) || isPlainObject(v)) && depth < maxDepth;
    const isOpen = expanded[id] ?? (depth < 2);

    const header = (
      <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
        {canExpand ? (
          <button
            onClick={() => toggle(id)}
            style={{ fontSize: 11, padding: "1px 6px", borderRadius: 8, border: "1px solid #e5e7eb", background: "white" }}
            title={isOpen ? "Collapse" : "Expand"}
          >
            {isOpen ? "▾" : "▸"}
          </button>
        ) : (
          <span style={{ width: 28 }} />
        )}

        <button
          onClick={() => onPick && onPick(path, v)}
          disabled={!onPick}
          style={{
            fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
            fontSize: 12,
            border: "1px solid transparent",
            background: "transparent",
            padding: 0,
            cursor: onPick ? "pointer" : "default",
            textAlign: "left",
          }}
          title={onPick ? "Click to extract this path" : ""}
        >
          <span style={{ opacity: 0.8 }}>{label}</span>
          {path ? <span style={{ opacity: 0.6 }}> · {path}</span> : null}
        </button>

        <span style={{ marginLeft: 6, fontSize: 12, opacity: 0.75 }}>{previewScalar(v)}</span>
      </div>
    );

    if (!canExpand || !isOpen) {
      return (
        <div key={id} style={{ marginLeft: depth ? 18 : 0, padding: "2px 0" }}>
          {header}
        </div>
      );
    }

    const children: React.ReactNode[] = [];
    if (Array.isArray(v)) {
      for (let i = 0; i < v.length; i++) {
        const p2 = joinPath(path, `[${i}]`);
        children.push(renderNode(v[i], p2, depth + 1, `[${i}]`));
      }
    } else if (isPlainObject(v)) {
      const keys = Object.keys(v);
      keys.sort();
      for (const k of keys) {
        const p2 = joinPath(path, k);
        children.push(renderNode(v[k], p2, depth + 1, k));
      }
    }

    return (
      <div key={id} style={{ marginLeft: depth ? 18 : 0, padding: "2px 0" }}>
        {header}
        <div style={{ marginTop: 2 }}>{children}</div>
      </div>
    );
  };

  return (
    <div style={{ fontSize: 12, lineHeight: 1.35 }}>
      <div style={{ fontWeight: 700, marginBottom: 6 }}>{rootLabel}</div>
      {renderNode(value, basePath, 0, "root")}
    </div>
  );
}
