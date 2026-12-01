"use client";
import ActionForm from "../_product/ActionForm";
import { useAccessKey } from "../_product/useAccessKey";
import { apiFetch } from "../_product/client";

import { useEffect, useState } from "react";
import { API_BASE } from "../../lib/api";
import { Badge, CommitField, Empty, ErrorPanel } from "../components/ui";

type Model = { id: string; name: string; modality: string; license: string; vram_mb: number; status: string };

export default function ModelsPage() {
  const [key, setKey] = useAccessKey();
  const [list, setList] = useState<Model[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { if (key) void load(key); }, [key]);

  async function load(k: string) {
    setKey(k);
    if (!k) return;
    setError(null);
    try {
      const res = await apiFetch(`${API_BASE}/models`, { headers: { "X-API-Key": k } });
      if (!res.ok) {
        setList(null);
        setError(`${res.status}: ${(await res.json().catch(() => ({}))).detail || res.statusText}`);
        return;
      }
      setList(((await res.json()).data ?? []) as Model[]);
    } catch (e) {
      setError(`API unreachable (${API_BASE}): ${String(e)}`);
    }
  }

  return (
    <>
      <h1>Models</h1>
      <p className="lede">Registry with revision, license and VRAM estimate. The scheduler only places jobs on workers that fit the model&apos;s declared memory — pooled VRAM is never claimed.</p>
      <CommitField id="apikey" type="password" label="API key" placeholder="os_…" value={key}
        onCommit={load} hint="Applied on Enter/blur." />
      <ActionForm title="Register model" path="/models" fields={[{name:'name',label:'Model name'},{name:'modality',label:'Modality',options:['image','video','audio','model3d']},{name:'license',label:'Model license'},{name:'vram_mb',label:'Required VRAM in MB',type:'number',initial:0}]} onSaved={()=>void load(key)}/><p>Install local weights before generation: <code>python scripts/product.py run --rm api python -m app.model_setup image</code>. Review the model license in the installation guide.</p>
      {error && <ErrorPanel title="Models unavailable" detail={error} />}
      {!key && <Empty>Enter an API key to list registered models.</Empty>}
      {list && list.length === 0 && <Empty>No models yet. POST /models as a manager.</Empty>}
      {list && list.length > 0 && (
        <table>
          <caption>Licenses are displayed before any use; restricted models are never auto-downloaded.</caption>
          <thead><tr><th scope="col">Name</th><th scope="col">Modality</th><th scope="col">License</th><th scope="col">VRAM</th><th scope="col">Status</th></tr></thead>
          <tbody>
            {list.map((m) => (
              <tr key={m.id}>
                <td>{m.name}<div className="mono" style={{ color: "var(--muted)" }}>{m.id}</div></td>
                <td className="mono">{m.modality}</td>
                <td>{m.license}</td>
                <td className="mono">{m.vram_mb} MB</td>
                <td><Badge value={m.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
