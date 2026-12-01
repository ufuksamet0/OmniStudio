"use client";
import { useAccessKey } from "../_product/useAccessKey";
import { apiFetch } from "../_product/client";

import { useEffect, useState } from "react";
import { API_BASE } from "../../lib/api";
import { Badge, CommitField, Empty, ErrorPanel } from "../components/ui";

type Bench = { id: string; modality: string; status: string; wall_ms: number; output_bytes: number; vram_reported_mb: number; hardware: string };

export default function BenchmarksPage() {
  const [key, setKey] = useAccessKey();
  const [list, setList] = useState<Bench[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { if (key) void load(key); }, [key]);

  async function load(k: string) {
    setKey(k);
    if (!k) return;
    setError(null);
    try {
      const res = await apiFetch(`${API_BASE}/benchmarks`, { headers: { "X-API-Key": k } });
      if (!res.ok) {
        setList(null);
        setError(`${res.status}: ${(await res.json().catch(() => ({}))).detail || res.statusText}`);
        return;
      }
      setList(((await res.json()).data ?? []) as Bench[]);
    } catch (e) {
      setError(`API unreachable (${API_BASE}): ${String(e)}`);
    }
  }

  return (
    <>
      <h1>Benchmarks</h1>
      <p className="lede">Pinned model + seed + settings runs. VRAM is the registry&apos;s declared figure (no NVML here) — reported, never measured.</p>
      <CommitField id="apikey" type="password" label="API key" placeholder="os_…" value={key}
        onCommit={load} hint="Applied on Enter/blur." />
      {error && <ErrorPanel title="Benchmarks unavailable" detail={error} />}
      {!key && <Empty>Enter an API key to list benchmark runs.</Empty>}
      {list && list.length === 0 && <Empty>No runs yet. POST /benchmarks to record a pinned run.</Empty>}
      {list && list.length > 0 && (
        <table>
          <caption>Wall time per pinned run; reproducibility is verified by byte-identical assets.</caption>
          <thead><tr><th scope="col">Run</th><th scope="col">Modality</th><th scope="col">Status</th><th scope="col">Wall</th><th scope="col">Bytes</th><th scope="col">VRAM (declared)</th></tr></thead>
          <tbody>
            {list.map((b) => (
              <tr key={b.id}>
                <td className="mono">{b.id}</td>
                <td className="mono">{b.modality}</td>
                <td><Badge value={b.status} /></td>
                <td className="mono">{b.wall_ms} ms</td>
                <td className="mono">{b.output_bytes} B</td>
                <td className="mono">{b.vram_reported_mb} MB</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
