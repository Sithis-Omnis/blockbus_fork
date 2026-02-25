import React from "react";
import { Handle, Position } from "reactflow";

export type OpNodeData = {
  op: string;
  label: string;
  category: string;
  color: string;
  borderStyle?: "solid" | "dashed" | "dotted";
  paramsText: string;
  // dynamic port handles (not exported)
  __inPorts?: string[];
  __outPorts?: string[];
  // transient (not exported)
  __runActive?: boolean;
  __runTouched?: boolean;
};

export default function OpNode({ data }: { data: OpNodeData }) {
  const border = `2px ${data.borderStyle || "solid"} ${data.color || "#111827"}`;
  const bg = "#ffffff";
  const shadow = data.__runActive ? "0 0 0 3px rgba(59,130,246,0.25)" : data.__runTouched ? "0 0 0 2px rgba(16,185,129,0.18)" : "none";

  const inPorts = (data.__inPorts && data.__inPorts.length) ? data.__inPorts : ["in"];
  const outPorts = (data.__outPorts && data.__outPorts.length) ? data.__outPorts : ["out"];

  const handleGap = 14;
  const handleTop0 = 18;

  return (
    <div
      style={{
        border,
        borderRadius: 14,
        padding: "10px 12px",
        background: bg,
        minWidth: 170,
        boxShadow: shadow,
        position: "relative",
      }}
    >
      {inPorts.map((p, i) => (
        <Handle
          key={`in-${p}`}
          id={p}
          type="target"
          position={Position.Left}
          style={{ width: 10, height: 10, top: handleTop0 + i * handleGap }}
          title={p}
        />
      ))}
      <div style={{ fontWeight: 800, fontSize: 13, lineHeight: 1.1 }}>{data.label || data.op}</div>
      <div style={{ fontSize: 11, opacity: 0.8, marginTop: 4 }}>{data.category || "Other"}</div>
      <div style={{ fontSize: 10, opacity: 0.75, marginTop: 4, fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace" }}>
        {data.op}
      </div>
      {outPorts.map((p, i) => (
        <Handle
          key={`out-${p}`}
          id={p}
          type="source"
          position={Position.Right}
          style={{ width: 10, height: 10, top: handleTop0 + i * handleGap }}
          title={p}
        />
      ))}
    </div>
  );
}
