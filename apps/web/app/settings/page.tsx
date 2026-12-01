"use client";
import { useAccessKey } from "../_product/useAccessKey";
import { apiFetch } from "../_product/client";

import { useEffect, useState } from "react";
import { API_BASE } from "../../lib/api";
import { CommitField, Empty, ErrorPanel } from "../components/ui";

export default function SettingsPage() {
  const [key, setKey] = useAccessKey();
  const [settings, setSettings] = useState<Record<string, string | number> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { if (key) void load(key); }, [key]);

  async function load(k: string) {
    setKey(k);
    if (!k) return;
    setError(null);
    try {
      const res = await apiFetch(`${API_BASE}/settings`, { headers: { "X-API-Key": k } });
      if (!res.ok) {
        setSettings(null);
        setError(`${res.status}: ${(await res.json().catch(() => ({}))).detail || res.statusText}`);
        return;
      }
      setSettings(await res.json());
    } catch (e) {
      setError(`API unreachable (${API_BASE}): ${String(e)}`);
    }
  }

  return (
    <>
      <h1>Settings</h1>
      <p className="lede">Effective server limits and policies. Quotas are enforced server-side; this page only reports them.</p>
      <CommitField id="apikey" type="password" label="API key" placeholder="os_…" value={key}
        onCommit={load} hint="Applied on Enter/blur." />
      {error && <ErrorPanel title="Settings unavailable" detail={error} />}
      {!key && <Empty>Enter an API key to view effective settings.</Empty>}
      {settings && (
        <table>
          <caption>Read-only view of the running configuration.</caption>
          <thead><tr><th scope="col">Setting</th><th scope="col">Value</th></tr></thead>
          <tbody>
            {Object.entries(settings).map(([k, v]) => (
              <tr key={k}><td className="mono">{k}</td><td className="mono">{String(v)}</td></tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
