"use client";
import { useAccessKey } from "../_product/useAccessKey";
import { apiFetch } from "../_product/client";

import { useEffect, useState } from "react";
import { API_BASE } from "../../lib/api";
import { Badge, CommitField, Empty, ErrorPanel } from "../components/ui";

type Job = { id: string; modality: string; status: string; worker_id: string; priority: number };

export default function QueuePage() {
  const [key, setKey] = useAccessKey();
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { if (key) void load(key); }, [key]);

  async function load(k: string) {
    setKey(k);
    if (!k) return;
    setError(null);
    try {
      const res = await apiFetch(`${API_BASE}/jobs?limit=50`, { headers: { "X-API-Key": k } });
      if (!res.ok) {
        setJobs(null);
        setError(`${res.status}: ${(await res.json().catch(() => ({}))).detail || res.statusText}`);
        return;
      }
      setJobs(((await res.json()).data ?? []) as Job[]);
    } catch (e) {
      setError(`API unreachable (${API_BASE}): ${String(e)}`);
    }
  }

  async function cancel(id: string) {
    if (!confirm(`Cancel job ${id}? The worker process will be terminated.`)) return;
    const res = await apiFetch(`${API_BASE}/jobs/${id}/cancel`, {
      method: "POST", headers: { "X-API-Key": key, "Content-Type": "application/json" },
    });
    if (!res.ok) setError(`${res.status}: ${(await res.json().catch(() => ({}))).detail || res.statusText}`);
    else await load(key);
  }

  async function retry(id: string) {
    try { const response = await apiFetch(`${API_BASE}/jobs/${id}/retry`, {method: "POST"}); if (!response.ok) throw new Error((await response.json()).detail || "Retry failed"); await load(key); } catch(error) {setError(String(error));}
  }

  return (
    <>
      <h1>Queue</h1>
      <p className="lede">Live reservations and terminal states. Cancelling a running job terminates its worker process and frees the allocation.</p>
      <CommitField id="apikey" type="password" label="API key" placeholder="os_…" value={key}
        onCommit={load} hint="Applied on Enter/blur." />
      {error && <ErrorPanel title="Queue unavailable" detail={error} />}
      {!key && <Empty>Enter an API key to inspect the queue.</Empty>}
      {jobs && jobs.length === 0 && <Empty>No jobs yet. Submit one from Studio.</Empty>}
      {jobs && jobs.length > 0 && (
        <table>
          <caption>Newest first. Cancellation is safe at any point before terminal state.</caption>
          <thead><tr><th scope="col">Job</th><th scope="col">Modality</th><th scope="col">Status</th><th scope="col">Worker</th><th scope="col"><span className="sr">Actions</span></th></tr></thead>
          <tbody>
            {jobs.map((j) => (
              <tr key={j.id}>
                <td className="mono">{j.id}</td>
                <td className="mono">{j.modality}</td>
                <td><Badge value={j.status} /></td>
                <td className="mono">{j.worker_id || "—"}</td>
                <td>{["queued", "running"].includes(j.status) && <button className="btn" onClick={() => cancel(j.id)}>Cancel</button>}{["failed", "cancelled"].includes(j.status) && <button className="btn" onClick={() => retry(j.id)}>Retry as new job</button>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
