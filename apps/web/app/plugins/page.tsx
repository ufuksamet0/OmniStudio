"use client";
import { useAccessKey } from "../_product/useAccessKey";
import { apiFetch } from "../_product/client";

import { useEffect, useState } from "react";
import { API_BASE } from "../../lib/api";
import { Badge, CommitField, Empty, ErrorPanel } from "../components/ui";

type Plugin = { id: string; name: string; status: string; versions: string[] };

export default function PluginsPage() {
  const [key, setKey] = useAccessKey();
  const [list, setList] = useState<Plugin[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { if (key) void load(key); }, [key]);

  async function load(k: string) {
    setKey(k);
    if (!k) return;
    setError(null);
    try {
      const res = await apiFetch(`${API_BASE}/plugins`, { headers: { "X-API-Key": k } });
      if (!res.ok) {
        setList(null);
        setError(`${res.status}: ${(await res.json().catch(() => ({}))).detail || res.statusText}`);
        return;
      }
      setList(((await res.json()).data ?? []) as Plugin[]);
    } catch (e) {
      setError(`API unreachable (${API_BASE}): ${String(e)}`);
    }
  }

  return (
    <>
      <h1>Plugins</h1>
      <p className="lede">Versioned manifests with typed ports. Manifests carrying code are rejected at install — plugins declare ports, never behavior.</p>
      <CommitField id="apikey" type="password" label="API key" placeholder="os_…" value={key}
        onCommit={load} hint="Applied on Enter/blur." />
      {error && <ErrorPanel title="Plugins unavailable" detail={error} />}
      {!key && <Empty>Enter an API key to list installed plugins.</Empty>}
      {list && list.length === 0 && <Empty>No plugins installed. POST /plugins/install as a manager.</Empty>}
      {list && list.length > 0 && (
        <table>
          <caption>Allowlisted ports only; duplicate versions conflict.</caption>
          <thead><tr><th scope="col">Name</th><th scope="col">Status</th><th scope="col">Versions</th></tr></thead>
          <tbody>
            {list.map((p) => (
              <tr key={p.id}>
                <td>{p.name}<div className="mono" style={{ color: "var(--muted)" }}>{p.id}</div></td>
                <td><Badge value={p.status} /></td>
                <td className="mono">{p.versions.join(", ")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
