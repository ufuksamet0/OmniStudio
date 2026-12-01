"use client";
import ActionForm from "../_product/ActionForm";
import { useAccessKey } from "../_product/useAccessKey";
import { apiFetch } from "../_product/client";

import { useEffect, useState } from "react";
import { API_BASE } from "../../lib/api";
import { Badge, CommitField, Empty, ErrorPanel } from "../components/ui";

type Worker = { id: string; name: string; capabilities: string; running_jobs: number; vram_mb: number; status: string };

export default function FleetPage() {
  const [key, setKey] = useAccessKey();
  const [list, setList] = useState<Worker[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { if (key) void load(key); }, [key]);

  async function load(k: string) {
    setKey(k);
    if (!k) return;
    setError(null);
    try {
      const res = await apiFetch(`${API_BASE}/workers`, { headers: { "X-API-Key": k } });
      if (!res.ok) {
        setList(null);
        setError(`${res.status}: ${(await res.json().catch(() => ({}))).detail || res.statusText}`);
        return;
      }
      setList(((await res.json()).data ?? []) as Worker[]);
    } catch (e) {
      setError(`API unreachable (${API_BASE}): ${String(e)}`);
    }
  }

  return (
    <>
      <h1>Fleet</h1>
      <p className="lede">Declared worker capacity (no NVML on this host — memory is declared, not measured). Each running job holds an equal share; the scheduler never overbooks.</p>
      <CommitField id="apikey" type="password" label="API key" placeholder="os_…" value={key}
        onCommit={load} hint="Applied on Enter/blur." />
      <ActionForm title="Register worker" path="/workers" fields={[{name:'name',label:'Worker name'},{name:'capabilities',label:'Capabilities (JSON array)',type:'json',initial:'["image","audio","model3d"]'},{name:'vram_mb',label:'Available VRAM in MB',type:'number',initial:0}]} onSaved={()=>void load(key)}/>
      {error && <ErrorPanel title="Fleet unavailable" detail={error} />}
      {!key && <Empty>Enter an API key to list workers.</Empty>}
      {list && list.length === 0 && <Empty>No workers registered. POST /workers as a manager.</Empty>}
      {list && list.length > 0 && (
        <table>
          <caption>Capabilities gate placement; VRAM is a declared budget, not a sensor reading here.</caption>
          <thead><tr><th scope="col">Name</th><th scope="col">Capabilities</th><th scope="col">VRAM</th><th scope="col">Running</th><th scope="col">Status</th></tr></thead>
          <tbody>
            {list.map((w) => (
              <tr key={w.id}>
                <td>{w.name}<div className="mono" style={{ color: "var(--muted)" }}>{w.id}</div></td>
                <td className="mono">{JSON.parse(w.capabilities || "[]").join(", ")}</td>
                <td className="mono">{w.vram_mb} MB</td>
                <td className="mono">{w.running_jobs}</td>
                <td><Badge value={w.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
