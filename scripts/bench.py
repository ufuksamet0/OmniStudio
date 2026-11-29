#!/usr/bin/env python3
"""Reproducible OmniStudio bench: API latency + generation wall times + pinned benchmark.

Requires a running API. KEY via ATLAS_KEY, worker with all capabilities needed
(the script registers model+worker if missing is NOT done — run demo.sh first).
Writes docs/evidence/bench-omni.json. 429s retried with backoff; sleeps excluded.
"""
import json, os, time, urllib.request, urllib.error

BASE = os.environ.get("BASE_URL", "http://localhost:8092")
OUT = os.environ.get("OUT", "docs/evidence/bench-omni.json")
N = int(os.environ.get("N", "30"))
KEY = os.environ.get("ATLAS_KEY", "").strip()
assert KEY, "set ATLAS_KEY"

RETRIES = {"n": 0}


def api(path, body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    h = {"Content-Type": "application/json", "X-API-Key": KEY}
    if headers:
        h.update(headers)
    for attempt in range(4):
        t0 = time.perf_counter()
        try:
            req = urllib.request.Request(BASE + path, data=data, headers=h,
                                         method="POST" if body is not None else "GET")
            with urllib.request.urlopen(req, timeout=300) as r:
                ct = r.headers.get("Content-Type", "")
                raw = r.read()
                out = json.loads(raw) if "json" in ct else {"bytes": len(raw)}
            return out, (time.perf_counter() - t0) * 1000
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 3:
                raise
            RETRIES["n"] += 1
            time.sleep(2 * (attempt + 1))


def pct(vals, p):
    vals = sorted(vals)
    k = max(0, min(len(vals) - 1, -(-len(vals) * p // 100) - 1))
    return round(vals[k], 2)


def wait_job(jid, timeout=240):
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout:
        j, _ = api(f"/jobs/{jid}")
        if j["status"] in ("succeeded", "failed", "cancelled"):
            return j
        time.sleep(0.5)
    raise TimeoutError(jid)


# API latency: cheap endpoints
cheap_ms = {"validate": [], "list": [], "settings": []}
graph = {"nodes": [{"id": "a", "type": "prompt"}, {"id": "b", "type": "generate_image"},
                   {"id": "c", "type": "output"}],
         "edges": [{"from": "a", "to": "b", "port": "prompt"}, {"from": "b", "to": "c", "port": "image"}]}
for _ in range(N):
    _, dt = api("/workflows/validate", {"name": "w", "modality": "image", "graph": graph})
    cheap_ms["validate"].append(round(dt, 2))
    _, dt = api("/jobs?limit=10")
    cheap_ms["list"].append(round(dt, 2))
    _, dt = api("/settings")
    cheap_ms["settings"].append(round(dt, 2))

# Generation wall times (one pinned job per modality)
models = {m["modality"]: m["id"] for m in api("/models")[0]["data"]}
gen = {}
for modality, params in (("image", {"width": 256, "height": 256}), ("audio", {"seconds": 0.5}),
                         ("video", {"frames": 8, "fps": 8}), ("model3d", {})):
    if modality not in models:
        gen[modality] = {"skipped": "no model registered"}
        continue
    t0 = time.perf_counter()
    j, _ = api(f"/generate/{modality}", {"model_id": models[modality], "prompt": "bench",
                                         "seed": 11, "params": params})
    done = wait_job(j["id"])
    wall = round((time.perf_counter() - t0) * 1000, 1)
    ev, _ = api(f"/jobs/{j['id']}/events")
    n_ev = len(ev["data"])
    gen[modality] = {"wall_ms": wall, "status": done["status"], "events": n_ev}
    assert done["status"] == "succeeded", done

# Pinned benchmark run (image)
bench = None
if "image" in models:
    b, _ = api("/benchmarks", {"modality": "image", "model_id": models["image"],
                               "prompt": "bench", "seed": 11, "params": {"width": 256, "height": 256}})
    bench = {k: b[k] for k in ("wall_ms", "output_bytes", "vram_reported_mb", "status")}

out = {
    "n": N,
    "api_ms": {k: {"min": min(v), "p50": pct(v, 50), "p95": pct(v, 95), "p99": pct(v, 99), "max": max(v)}
               for k, v in cheap_ms.items()},
    "generate_wall_ms": gen,
    "pinned_benchmark": bench,
    "rate_limited_retries": RETRIES["n"],
    "hardware": "Apple M2, no NVML (declared VRAM only)",
    "note": "sequential; generation wall includes 0.5s status-poll granularity + subprocess spawn",
}
os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
json.dump(out, open(OUT, "w"), indent=2)
print(json.dumps(out))
print("bench:", OUT)
