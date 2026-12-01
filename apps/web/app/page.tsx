"use client";
import { useAccessKey } from "./_product/useAccessKey";
import { apiFetch } from "./_product/client";

import { useState } from "react";
import { API_BASE } from "../lib/api";
import { Badge, CommitField, Empty, ErrorPanel } from "./components/ui";

type Job = { id: string; status: string; modality: string; worker_id: string };
type Ev = { seq: number; type: string; payload: { stage?: string; pct?: number; to?: string } };

const MODS = ["image", "audio", "video", "model3d"];

export default function StudioPage() {
  const [key, setKey] = useAccessKey();
  const [mod, setMod] = useState("image");
  const [prompt, setPrompt] = useState("red circle");
  const [seed, setSeed] = useState("7");
  const [job, setJob] = useState<Job | null>(null);
  const [pct, setPct] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function run(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setError(null); setJob(null); setPct(0);
    try {
      const res = await apiFetch(`${API_BASE}/generate/${mod}`, {
        method: "POST",
        headers: { "X-API-Key": key, "Content-Type": "application/json" },
        body: JSON.stringify({ prompt, seed: Number(seed) || 0 }),
      });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) {
        setError(`${res.status}: ${body.detail || res.statusText}`);
        return;
      }
      const j = body as Job;
      setJob(j);
      // Poll until terminal (slice: jobs finish in seconds).
      for (let i = 0; i < 900; i++) {
        await new Promise((r) => setTimeout(r, 1000));
        const jr = await apiFetch(`${API_BASE}/jobs/${j.id}`, { headers: { "X-API-Key": key } });
        const jd = (await jr.json()) as Job;
        setJob(jd);
        const er = await apiFetch(`${API_BASE}/jobs/${j.id}/events`, { headers: { "X-API-Key": key } });
        const evs = ((await er.json()).data ?? []) as Ev[];
        const last = [...evs].reverse().find((x) => x.type === "progress" && typeof x.payload.pct === "number");
        if (last?.payload.pct != null) setPct(last.payload.pct);
        if (["succeeded", "failed", "cancelled"].includes(jd.status)) break;
      }
    } catch (err) {
      setError(String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <h1>Studio</h1>
      <p className="lede">Create images, speech, video and simple 3D assets with your configured runtime. Local models must be installed before generation.</p>
      <form onSubmit={run}>
        <CommitField id="apikey" type="password" label="API key" placeholder="os_…" value={key}
          onCommit={setKey} hint="Applied on Enter/blur. Bootstrap the first key with POST /keys." />
        <div className="field">
          <label htmlFor="mod">Modality</label>
          <select id="mod" value={mod} onChange={(e) => setMod(e.target.value)}>
            {MODS.map((m) => <option key={m} value={m}>{m}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="prompt">Prompt</label>
          <input id="prompt" value={prompt} onChange={(e) => setPrompt(e.target.value)} maxLength={2000} required />
        </div>
        <div className="field" style={{ maxWidth: 200 }}>
          <label htmlFor="seed">Seed</label>
          <input id="seed" value={seed} onChange={(e) => setSeed(e.target.value.replace(/[^0-9]/g, ""))} />
        </div>
        <button className="btn primary" type="submit" disabled={busy || !key}>{busy ? "Generating…" : "Generate"}</button>
      </form>
      {error && <div style={{ marginTop: 16 }}><ErrorPanel title="Generation failed" detail={error} /></div>}
      {job && (
        <div style={{ marginTop: 16 }} role="status" aria-live="polite">
          <p><Badge value={job.status} /> <span className="mono hint">{job.id} · {job.modality} · {job.worker_id || "unassigned"}</span></p>
          {job.status === "running" && (
            <div className="prog" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label="job progress">
              <div style={{ width: `${pct}%` }} />
            </div>
          )}
        </div>
      )}
      {!job && !error && <div style={{ marginTop: 16 }}><Empty>Submit a prompt to start a tracked job. Progress streams from the isolated worker.</Empty></div>}
    </>
  );
}
