export async function readTextFile(file: File): Promise<string> {
  return await file.text();
}

export function downloadText(filename: string, text: string) {
  const blob = new Blob([text], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function safeJsonParse<T>(txt: string): { ok: true; value: T } | { ok: false; error: string } {
  try {
    return { ok: true, value: JSON.parse(txt) as T };
  } catch (e: any) {
    return { ok: false, error: e?.message ?? String(e) };
  }
}
