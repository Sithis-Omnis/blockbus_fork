import React, { useMemo } from "react";

function isPlainObject(v: any): v is Record<string, any> {
  return v && typeof v === "object" && !Array.isArray(v);
}

function toCell(v: any): string {
  if (v === null) return "null";
  if (v === undefined) return "";
  if (typeof v === "string") return v;
  if (typeof v === "number" || typeof v === "boolean") return String(v);
  try {
    return JSON.stringify(v);
  } catch {
    return String(v);
  }
}

export function TableView(props: { value: any }) {
  const { value } = props;

  const { rows, cols } = useMemo(() => {
    if (!Array.isArray(value)) return { rows: [] as any[], cols: [] as string[] };
    const objs = value.filter(isPlainObject);
    if (!objs.length) return { rows: [] as any[], cols: [] as string[] };
    const colSet = new Set<string>();
    for (const o of objs.slice(0, 50)) {
      for (const k of Object.keys(o)) colSet.add(k);
    }
    const cols = Array.from(colSet);
    cols.sort();
    return { rows: objs.slice(0, 200), cols };
  }, [value]);

  if (!rows.length || !cols.length) {
    return <div style={{ fontSize: 12, opacity: 0.8 }}>Aucune table détectée (attendu: array of objects).</div>;
  }

  return (
    <div style={{ overflow: "auto", maxHeight: 320, border: "1px solid #e5e7eb", borderRadius: 12 }}>
      <table style={{ borderCollapse: "collapse", width: "100%", fontSize: 12 }}>
        <thead>
          <tr>
            {cols.map((c) => (
              <th
                key={c}
                style={{
                  position: "sticky",
                  top: 0,
                  background: "#f9fafb",
                  borderBottom: "1px solid #e5e7eb",
                  textAlign: "left",
                  padding: "8px 10px",
                  fontWeight: 700,
                }}
              >
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} style={{ borderBottom: "1px solid #f3f4f6" }}>
              {cols.map((c) => (
                <td key={c} style={{ padding: "6px 10px", verticalAlign: "top" }}>
                  {toCell((r as any)[c])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <div style={{ padding: 8, fontSize: 11, opacity: 0.7 }}>
        Showing {rows.length} rows (max 200) · Columns: {cols.length}
      </div>
    </div>
  );
}
