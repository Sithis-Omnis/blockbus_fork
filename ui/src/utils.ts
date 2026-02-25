/* Minimal helpers for the UI.
 *
 * This is intentionally small and best-effort. The UI is non-normative.
 */

export type TemplateOptions = {
  includeOptional?: boolean;
};

// Best-effort template generation from a JSON Schema-like object.
// Supports: type, properties, required, default, enum, items.
export function templateFromJsonSchema(schema: any, opts: TemplateOptions = {}): any {
  if (!schema || typeof schema !== "object") return undefined;

  // Handle oneOf/anyOf by picking the first (best-effort)
  if (Array.isArray(schema.oneOf) && schema.oneOf.length) return templateFromJsonSchema(schema.oneOf[0], opts);
  if (Array.isArray(schema.anyOf) && schema.anyOf.length) return templateFromJsonSchema(schema.anyOf[0], opts);

  if (schema.default !== undefined) return deepClone(schema.default);

  const t = schema.type;
  if (t === "string") {
    if (Array.isArray(schema.enum) && schema.enum.length) return schema.enum[0];
    return "";
  }
  if (t === "integer") return 0;
  if (t === "number") return 0;
  if (t === "boolean") return false;

  if (t === "array") {
    const itemTpl = templateFromJsonSchema(schema.items, opts);
    // Arrays are tricky: default to empty unless schema suggests a minItems.
    const minItems = typeof schema.minItems === "number" ? schema.minItems : 0;
    if (minItems > 0) {
      const arr: any[] = [];
      for (let i = 0; i < minItems; i++) arr.push(deepClone(itemTpl));
      return arr;
    }
    return [];
  }

  // Default to object
  const props = schema.properties && typeof schema.properties === "object" ? schema.properties : {};
  const req = new Set(Array.isArray(schema.required) ? schema.required.map(String) : []);

  const out: Record<string, any> = {};
  for (const [k, s] of Object.entries<any>(props)) {
    const isRequired = req.has(k);
    if (!isRequired && !opts.includeOptional) continue;
    out[k] = templateFromJsonSchema(s, opts);
  }
  return out;
}

function deepClone(x: any): any {
  try {
    return JSON.parse(JSON.stringify(x));
  } catch {
    return x;
  }
}

// Best-effort JSON diff: returns changed dotted paths.
export function diffJsonPaths(a: any, b: any, prefix: string = ""): string[] {
  const out: string[] = [];

  const pa = (x: any) => {
    try { return JSON.stringify(x); } catch { return String(x); }
  };

  // Same reference / simple equality
  if (a === b) return out;

  const ta = typeof a;
  const tb = typeof b;
  const isObjA = a && ta === 'object';
  const isObjB = b && tb === 'object';

  // Primitive / mismatched types
  if (!isObjA || !isObjB) {
    if (pa(a) !== pa(b)) out.push(prefix || "<root>");
    return out;
  }

  // Arrays
  if (Array.isArray(a) || Array.isArray(b)) {
    if (!Array.isArray(a) || !Array.isArray(b)) {
      out.push(prefix || "<root>");
      return out;
    }
    const n = Math.max(a.length, b.length);
    for (let i = 0; i < n; i++) {
      const p = prefix ? `${prefix}[${i}]` : `[${i}]`;
      out.push(...diffJsonPaths(a[i], b[i], p));
    }
    return out;
  }

  // Objects
  const keys = new Set([...Object.keys(a || {}), ...Object.keys(b || {})]);
  for (const k of Array.from(keys).sort()) {
    const p = prefix ? `${prefix}.${k}` : k;
    out.push(...diffJsonPaths(a?.[k], b?.[k], p));
  }
  return out;
}
