"use client";
import { useAccessKey } from "../_product/useAccessKey";
import { apiFetch } from "../_product/client";

import { useEffect, useState } from "react";
import { API_BASE } from "../../lib/api";
import { CommitField, Empty, ErrorPanel } from "../components/ui";

type Asset = { id: string; sha256: string; modality: string; bytes: number; mime: string };

export default function AssetsPage() {
  const [key, setKey] = useAccessKey();
  const [list, setList] = useState<Asset[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { if (key) void load(key); }, [key]);

  async function load(k: string) {
    setKey(k);
    if (!k) return;
    setError(null);
    try {
      const res = await apiFetch(`${API_BASE}/assets`, { headers: { "X-API-Key": k } });
      if (!res.ok) {
        setList(null);
        setError(`${res.status}: ${(await res.json().catch(() => ({}))).detail || res.statusText}`);
        return;
      }
      setList(((await res.json()).data ?? []) as Asset[]);
    } catch (e) {
      setError(`API unreachable (${API_BASE}): ${String(e)}`);
    }
  }

  return (
    <>
      <h1>Assets</h1>
      <p className="lede">Content-addressed by SHA-256 (identical bytes dedupe). Downloads are signed and expire; executables are never stored.</p>
      <CommitField id="apikey" type="password" label="API key" placeholder="os_…" value={key}
        onCommit={load} hint="Applied on Enter/blur." />
      {error && <ErrorPanel title="Assets unavailable" detail={error} />}
      {!key && <Empty>Enter an API key to list assets.</Empty>}
      {list && list.length === 0 && <Empty>No assets yet. Generate from Studio.</Empty>}
      {list && list.length > 0 && (
        <table>
          <caption>SHA-256 is the filename; provenance is recorded at store time.</caption>
          <thead><tr><th scope="col">Asset</th><th scope="col">Modality</th><th scope="col">Size</th><th scope="col">SHA-256</th></tr></thead>
          <tbody>
            {list.map((a) => (
              <tr key={a.id}>
                <td className="mono">{a.id}</td>
                <td className="mono">{a.mime}</td>
                <td className="mono">{a.bytes} B</td>
                <td className="mono" title={a.sha256}>{a.sha256.slice(0, 16)}…</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
