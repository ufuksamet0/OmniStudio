import { apiFetch } from "../app/_product/client";
export const API_BASE = process.env.NEXT_PUBLIC_API || "/backend";

export async function getJSON<T>(path: string, key?: string): Promise<{ data: T | null; error: string | null }> {
  try {
    const res = await apiFetch(`${API_BASE}${path}`, { cache: "no-store", headers: key ? { "X-API-Key": key } : undefined });
    if (!res.ok) {
      let detail = res.statusText;
      try { detail = (await res.json()).detail || detail; } catch { /* non-JSON */ }
      return { data: null, error: `${res.status}: ${detail}` };
    }
    return { data: (await res.json()) as T, error: null };
  } catch (e) {
    return { data: null, error: `API unreachable (${API_BASE}): ${String(e)}` };
  }
}

export function when(ts: number): string {
  if (!ts) return "—";
  const mins = Math.round((Date.now() - ts * 1000) / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  return `${Math.round(mins / 60)}h ago`;
}
