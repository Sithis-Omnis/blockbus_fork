import React, { useMemo } from "react";

type Props = {
  schema: any;
  value: any;
  onChange: (next: any) => void;
  // Optional: show only these top-level keys (plus required keys).
  allowedKeys?: string[];
};

function isObj(x: any): x is Record<string, any> {
  return !!x && typeof x === "object" && !Array.isArray(x);
}

function coerceNumber(v: string, isInt: boolean) {
  const n = Number(v);
  if (Number.isNaN(n)) return isInt ? 0 : 0;
  return isInt ? Math.trunc(n) : n;
}

function Field({
  name,
  schema,
  value,
  required,
  onChange,
}: {
  name: string;
  schema: any;
  value: any;
  required: boolean;
  onChange: (nextVal: any) => void;
}) {
  const t = schema?.type;
  const title = schema?.title || name;
  const desc = schema?.description || "";

  const label = (
    <div style={{ display: "flex", gap: 8, alignItems: "baseline" }}>
      <div style={{ fontSize: 12, opacity: 0.85, fontWeight: 700 }}>{title}</div>
      {required ? <div style={{ fontSize: 11, opacity: 0.7 }}>(requis)</div> : null}
    </div>
  );

  // Enum
  if (t === "string" && Array.isArray(schema?.enum) && schema.enum.length) {
    return (
      <div style={{ marginBottom: 10 }}>
        {label}
        {desc ? <div style={{ fontSize: 11, opacity: 0.7, marginTop: 2 }}>{desc}</div> : null}
        <select value={String(value ?? schema.enum[0])} onChange={(e) => onChange(e.target.value)} style={{ width: "100%", marginTop: 6 }}>
          {schema.enum.map((x: any) => (
            <option key={String(x)} value={String(x)}>
              {String(x)}
            </option>
          ))}
        </select>
      </div>
    );
  }

  if (t === "string") {
    return (
      <div style={{ marginBottom: 10 }}>
        {label}
        {desc ? <div style={{ fontSize: 11, opacity: 0.7, marginTop: 2 }}>{desc}</div> : null}
        <input value={String(value ?? "")} onChange={(e) => onChange(e.target.value)} style={{ width: "100%", marginTop: 6 }} />
      </div>
    );
  }

  if (t === "integer" || t === "number") {
    const isInt = t === "integer";
    const isMissing = value === undefined || value === null;
    return (
      <div style={{ marginBottom: 10 }}>
        {label}
        {desc ? <div style={{ fontSize: 11, opacity: 0.7, marginTop: 2 }}>{desc}</div> : null}
        <input
          type="number"
          value={!required && isMissing ? "" : (value ?? 0)}
          placeholder={!required ? "(inherit)" : undefined}
          onChange={(e) => {
            const raw = e.target.value;
            if (!required && raw === "") {
              onChange(undefined);
              return;
            }
            onChange(coerceNumber(raw, isInt));
          }}
          style={{ width: "100%", marginTop: 6 }}
        />
      </div>
    );
  }

  if (t === "boolean") {

    if (!required) {
      const cur = value === undefined || value === null ? "inherit" : (!!value ? "true" : "false");
      return (
        <div style={{ marginBottom: 10 }}>
          {label}
          {desc ? <div style={{ fontSize: 11, opacity: 0.7, marginTop: 2 }}>{desc}</div> : null}
          <select
            value={cur}
            onChange={(e) => {
              const v = e.target.value;
              if (v === 'inherit') onChange(undefined);
              else onChange(v === 'true');
            }}
            style={{ width: "100%", marginTop: 6 }}
          >
            <option value="inherit">inherit</option>
            <option value="true">true</option>
            <option value="false">false</option>
          </select>
        </div>
      );
    }
    return (
      <div style={{ marginBottom: 10 }}>
        <label style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <input type="checkbox" checked={!!value} onChange={(e) => onChange(e.target.checked)} />
          <span style={{ fontSize: 12, opacity: 0.9, fontWeight: 700 }}>{title}</span>
          {required ? <span style={{ fontSize: 11, opacity: 0.7 }}>(requis)</span> : null}
        </label>
        {desc ? <div style={{ fontSize: 11, opacity: 0.7, marginTop: 2 }}>{desc}</div> : null}
      </div>
    );
  }

  if (t === "array") {
    const items = schema?.items || {};
    const itemType = items?.type;
    const arr: any[] = Array.isArray(value) ? value : [];

    const canSimpleList = itemType === "string" || itemType === "number" || itemType === "integer" || itemType === "boolean";

    if (canSimpleList) {
      return (
        <div style={{ marginBottom: 10 }}>
          {label}
          {desc ? <div style={{ fontSize: 11, opacity: 0.7, marginTop: 2 }}>{desc}</div> : null}
          <div style={{ display: "flex", flexDirection: "column", gap: 6, marginTop: 6 }}>
            {arr.map((it, idx) => (
              <div key={idx} style={{ display: "flex", gap: 6 }}>
                {itemType === "boolean" ? (
                  <input
                    type="checkbox"
                    checked={!!it}
                    onChange={(e) => {
                      const next = arr.slice();
                      next[idx] = e.target.checked;
                      onChange(next);
                    }}
                  />
                ) : (
                  <input
                    type={itemType === "string" ? "text" : "number"}
                    value={itemType === "string" ? String(it ?? "") : (it ?? 0)}
                    onChange={(e) => {
                      const next = arr.slice();
                      if (itemType === "string") next[idx] = e.target.value;
                      else next[idx] = coerceNumber(e.target.value, itemType === "integer");
                      onChange(next);
                    }}
                    style={{ flex: 1 }}
                  />
                )}
                <button
                  onClick={() => {
                    const next = arr.slice();
                    next.splice(idx, 1);
                    onChange(next);
                  }}
                  title="Retirer"
                >
                  −
                </button>
              </div>
            ))}
            <button
              onClick={() => {
                const next = arr.slice();
                if (itemType === "string") next.push("");
                else if (itemType === "boolean") next.push(false);
                else next.push(0);
                onChange(next);
              }}
              title="Ajouter"
            >
              +
            </button>
          </div>
        </div>
      );
    }

    // Complex arrays: fallback to JSON textarea
    return (
      <div style={{ marginBottom: 10 }}>
        {label}
        {desc ? <div style={{ fontSize: 11, opacity: 0.7, marginTop: 2 }}>{desc}</div> : null}
        <textarea
          value={JSON.stringify(arr, null, 2)}
          onChange={(e) => {
            try {
              const next = JSON.parse(e.target.value);
              if (Array.isArray(next)) onChange(next);
            } catch {
              // ignore invalid JSON edits
            }
          }}
          rows={6}
          style={{ width: "100%", fontFamily: "monospace", marginTop: 6 }}
        />
      </div>
    );
  }

  // object (or unknown): recurse if properties exist, else JSON.
  const props = schema?.properties;
  if (isObj(props)) {
    const req = new Set(Array.isArray(schema?.required) ? schema.required.map(String) : []);
    const obj = isObj(value) ? value : {};
    return (
      <div style={{ marginBottom: 10 }}>
        {label}
        {desc ? <div style={{ fontSize: 11, opacity: 0.7, marginTop: 2 }}>{desc}</div> : null}
        <div style={{ marginTop: 6, paddingLeft: 10, borderLeft: "2px solid #eee" }}>
          {Object.entries<any>(props).map(([k, s]) => (
            <Field
              key={k}
              name={k}
              schema={s}
              required={req.has(k)}
              value={obj[k]}
              onChange={(nv) => {
                const next = { ...obj, [k]: nv };
                onChange(next);
              }}
            />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div style={{ marginBottom: 10 }}>
      {label}
      {desc ? <div style={{ fontSize: 11, opacity: 0.7, marginTop: 2 }}>{desc}</div> : null}
      <textarea
        value={JSON.stringify(value ?? {}, null, 2)}
        onChange={(e) => {
          try {
            onChange(JSON.parse(e.target.value));
          } catch {
            // ignore
          }
        }}
        rows={6}
        style={{ width: "100%", fontFamily: "monospace", marginTop: 6 }}
      />
    </div>
  );
}

export default function SchemaForm({ schema, value, onChange, allowedKeys }: Props) {
  const rootSchema = useMemo(() => {
    // If schema doesn't declare type, assume object.
    if (!schema || typeof schema !== "object") return { type: "object", properties: {} };
    if (!schema.type && schema.properties) return { ...schema, type: "object" };
    return schema;
  }, [schema]);

  const filteredSchema = useMemo(() => {
    if (!allowedKeys || !Array.isArray(allowedKeys) || !allowedKeys.length) return rootSchema;
    const props = (rootSchema as any)?.properties;
    if (!props || typeof props !== 'object') return rootSchema;
    const req = new Set(Array.isArray((rootSchema as any)?.required) ? (rootSchema as any).required.map(String) : []);
    const allow = new Set(allowedKeys.map(String));
    const nextProps: any = {};
    for (const [k, v] of Object.entries<any>(props)) {
      if (req.has(String(k)) || allow.has(String(k))) nextProps[String(k)] = v;
    }
    return { ...(rootSchema as any), properties: nextProps };
  }, [rootSchema, allowedKeys]);


  // form expects an object at root
  const rootValue = isObj(value) ? value : {};

  if (!rootSchema) return null;

  return (
    <div style={{ padding: 10, border: "1px solid #eee", borderRadius: 10, background: "#fafafa" }}>
      <div style={{ fontWeight: 800, fontSize: 12, marginBottom: 8, opacity: 0.85 }}>Paramètres (formulaire)</div>
      <div style={{ paddingLeft: 4 }}><Field name="params" schema={{ ...filteredSchema, title: (filteredSchema as any).title ?? "" }} value={rootValue} required={true} onChange={onChange} /></div>
    </div>
  );
}
