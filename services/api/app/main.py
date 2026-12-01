"""OmniStudio FastAPI application (Phase 1: identity + health; slice grows here)."""
from __future__ import annotations

import time
import asyncio

from fastapi import Depends, FastAPI, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import assets as assets_, auth, benchplug, config, dag, sched, store
from .errors import cid, problem

app = FastAPI(title="OmniStudio", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["X-API-Key", "Authorization", "Content-Type", "X-Request-ID", "Idempotency-Key"],
    max_age=600,
)

_request_lock = asyncio.Lock()
_conn = None
_RL: dict = {"buckets": {}}


@app.on_event("startup")
def _startup_sweep() -> None:
    import os
    import shutil
    from pathlib import Path
    # Single API replica owns this database and these worker directories.
    conn = db()
    for job in conn.execute("SELECT id FROM jobs WHERE status IN ('queued','running')").fetchall():
        sched.transition(conn, job["id"], "failed", "Service restarted during execution; retry explicitly")
    conn.execute("UPDATE jobs SET worker_id='' WHERE status IN ('failed','cancelled','succeeded')")
    conn.commit()
    work_root = Path(os.environ.get("DATA_DIR", config.DATA_DIR))/"job-temp"
    if work_root.exists():
        shutil.rmtree(work_root)


def db():
    global _conn
    if _conn is None:
        import os as _os

        _conn = store.connect(_os.environ.get("DATA_DIR", config.DATA_DIR))
    return _conn


def _identity(request: Request) -> str:
    raw = request.headers.get("X-API-Key", "") or request.headers.get("Authorization", "")
    if raw:
        return "key:" + raw[:12]
    return "ip:" + (request.client.host if request.client else "?")


def current_key(request: Request,
                x_api_key: str = Header(default="", alias="X-API-Key"),
                authorization: str = Header(default="")):
    raw = x_api_key or (authorization[7:] if authorization.startswith("Bearer ") else "")
    key = auth.lookup(db(), raw) if raw else None
    if request.url.path == "/keys" and request.method == "POST":
        if db().execute("SELECT COUNT(*) FROM api_keys").fetchone()[0] == 0:
            return {"id": "bootstrap", "role": "owner", "scopes": ["manage", "write", "read"]}
    return key


def require(*scopes: str):
    def dep(request: Request, key=Depends(current_key)):
        if key is None:
            return problem(request, 401, "Unauthorized", "valid X-API-Key required")
        for s in scopes:
            if not auth.allows(key, s):
                return problem(request, 403, "Forbidden", f"scope '{s}' required (role: {key['role']})")
        return key

    return dep


@app.middleware("http")
async def guardrails(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > config.BODY_LIMIT_BYTES:
        return problem(request, 413, "Payload Too Large", f"body exceeds {config.BODY_LIMIT_BYTES} bytes")
    now, window, limit = time.time(), 60.0, config.RATE_LIMIT_RPM
    b = [t for t in _RL["buckets"].get(_identity(request), []) if now - t < window]
    if len(b) >= limit:
        resp = problem(request, 429, "Rate Limited", "per-identity rate limit (single replica)")
        resp.headers["Retry-After"] = "60"
        return resp
    b.append(now)
    _RL["buckets"][_identity(request)] = b
    async with _request_lock:
        resp = await call_next(request)
    resp.headers["X-Request-ID"] = cid(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    return resp


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/readyz")
def readyz():
    import shutil as _sh

    return {"ready": True, "db": "sqlite",
            "ffmpeg": bool(_sh.which(config.FFMPEG_BIN)),
            "gpu": "none-declared (no NVML on this host)"}


@app.get("/metrics")
def metrics(request: Request, key=Depends(require("read"))):
    if isinstance(key, JSONResponse):
        return key
    c = db()
    out = {}
    for t in ("models", "workflows", "jobs", "workers", "assets", "audit"):
        try:
            out[t] = c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        except Exception:
            out[t] = 0
    return out


class KeyIn(BaseModel):
    name: str = Field(default="default", max_length=64)
    role: str = Field(default="member", max_length=16)


@app.post("/keys", status_code=201)
def create_key(body: KeyIn, request: Request, key=Depends(require("manage"))):
    if isinstance(key, JSONResponse):
        return key
    if body.role not in auth.VALID_ROLES:
        return problem(request, 422, "Unprocessable", f"unknown role '{body.role}'")
    rec = auth.bootstrap_owner(db())
    if rec is not None:
        store.audit(db(), "bootstrap", "key.create", rec["prefix"])
        return {"id": "key_bootstrap", **rec, "note": "first key bootstraps owner"}
    import secrets as _s

    raw = auth.new_raw_key()
    kid = "key_" + _s.token_hex(6)
    db().execute(
        "INSERT INTO api_keys(id, prefix, key_hash, role, scopes, created_at) VALUES(?,?,?,?,?,?)",
        (kid, raw[:9], auth.hash_key(raw), body.role, ",".join(auth.ROLES[body.role]), int(time.time())),
    )
    db().commit()
    store.audit(db(), key.get("id", ""), "key.create", kid)
    return {"id": kid, "api_key": raw, "prefix": raw[:9], "role": body.role, "scopes": auth.ROLES[body.role]}


@app.get("/keys")
def list_keys(request: Request, key=Depends(require("manage"))):
    if isinstance(key, JSONResponse):
        return key
    rows = db().execute("SELECT id, prefix, role, revoked, created_at FROM api_keys ORDER BY created_at").fetchall()
    return {"data": [dict(r) for r in rows]}


MODALITIES = ("image", "audio", "video", "model3d")
def _base_dir() -> str:
    import os as _os

    # assets.py appends the 'assets' subdir itself; base stays flat.
    return _os.environ.get("ASSET_DIR", "") or _os.environ.get("DATA_DIR", config.DATA_DIR)


class ModelIn(BaseModel):
    name: str = Field(max_length=128)
    modality: str = Field(max_length=16)
    license: str = Field(default="unknown", max_length=64)
    vram_mb: int = Field(default=0, ge=0, le=10**6)
    checksum: str = Field(default="", max_length=128)
    params: dict = Field(default_factory=dict)


@app.post("/models", status_code=201)
def create_model(body: ModelIn, request: Request, key=Depends(require("manage"))):
    if isinstance(key, JSONResponse):
        return key
    if body.modality not in MODALITIES:
        return problem(request, 422, "Unprocessable", f"modality '{body.modality}' unsupported")
    import secrets as _s
    import time as _t

    mid = "mdl_" + _s.token_hex(6)
    db().execute("INSERT INTO models(id, name, modality, license, vram_mb, created_at) VALUES(?,?,?,?,?,?)",
                 (mid, body.name, body.modality, body.license, body.vram_mb, int(_t.time())))
    import json as _j

    db().execute("INSERT INTO model_revisions(model_id, rev, checksum, params, created_at) VALUES(?,?,?,?,?)",
                 (mid, 1, body.checksum, _j.dumps(body.params), int(_t.time())))
    db().commit()
    store.audit(db(), key.get("id", ""), "model.create", mid)
    return {"id": mid, "name": body.name, "modality": body.modality, "license": body.license,
            "vram_mb": body.vram_mb, "status": "available"}


@app.get("/models")
def list_models(request: Request, key=Depends(require("read"))):
    if isinstance(key, JSONResponse):
        return key
    return {"data": [dict(r) for r in db().execute("SELECT * FROM models ORDER BY created_at").fetchall()]}


class WorkflowIn(BaseModel):
    name: str = Field(max_length=128)
    modality: str = Field(max_length=16)
    graph: dict = Field(default_factory=dict)


@app.post("/workflows/validate")
def validate_workflow(body: WorkflowIn, request: Request, key=Depends(require("read"))):
    if isinstance(key, JSONResponse):
        return key
    ok, errors, topo = dag.validate(body.graph)
    return {"valid": ok, "errors": errors, "nodes": len(body.graph.get("nodes", [])),
            "order": [n.get("id") for n in topo]}


@app.post("/workflows", status_code=201)
def create_workflow(body: WorkflowIn, request: Request, key=Depends(require("write"))):
    if isinstance(key, JSONResponse):
        return key
    if body.modality not in MODALITIES:
        return problem(request, 422, "Unprocessable", f"modality '{body.modality}' unsupported")
    ok, errors, _ = dag.validate(body.graph)
    if not ok:
        return problem(request, 422, "Unprocessable", "; ".join(errors))
    import json as _j
    import secrets as _s
    import time as _t

    wid = "wf_" + _s.token_hex(6)
    db().execute("INSERT INTO workflows(id, name, modality, graph, version, created_at) VALUES(?,?,?,?,?,?)",
                 (wid, body.name, body.modality, _j.dumps(body.graph), 1, int(_t.time())))
    db().commit()
    return {"id": wid, "name": body.name, "modality": body.modality, "version": 1, "status": "draft"}


@app.get("/workflows")
def list_workflows(request: Request, key=Depends(require("read"))):
    if isinstance(key, JSONResponse):
        return key
    return {"data": [dict(r) for r in db().execute(
        "SELECT id, name, modality, version, status, created_at FROM workflows ORDER BY created_at").fetchall()]}


class ComfyIn(BaseModel):
    prompt: dict = Field(default_factory=dict)


@app.post("/workflows/import", status_code=201)
def import_workflow(body: ComfyIn, request: Request, key=Depends(require("write"))):
    if isinstance(key, JSONResponse):
        return key
    nodes, edges, unsupported = dag.import_comfy(body.prompt)
    return {"nodes": nodes, "edges": edges, "unsupported": unsupported,
            "note": "unsupported nodes are reported, never silently dropped"}


class WorkerIn(BaseModel):
    name: str = Field(max_length=64)
    capabilities: list[str] = Field(default_factory=list)
    vram_mb: int = Field(default=0, ge=0, le=10**6)


@app.post("/workers", status_code=201)
def register_worker(body: WorkerIn, request: Request, key=Depends(require("manage"))):
    if isinstance(key, JSONResponse):
        return key
    bad = [c for c in body.capabilities if c not in MODALITIES]
    if bad:
        return problem(request, 422, "Unprocessable", f"unknown capabilities: {bad}")
    import json as _j
    import secrets as _s
    import time as _t

    wid = "wrk_" + _s.token_hex(6)
    db().execute("INSERT INTO workers(id, name, capabilities, vram_mb, last_beat, created_at)"
                 " VALUES(?,?,?,?,?,?)",
                 (wid, body.name, _j.dumps(sorted(set(body.capabilities))), body.vram_mb,
                  int(_t.time()), int(_t.time())))
    db().commit()
    return {"id": wid, "name": body.name, "capabilities": body.capabilities, "vram_mb": body.vram_mb}


@app.post("/workers/heartbeat")
def worker_heartbeat(request: Request, key=Depends(require("read"))):
    if isinstance(key, JSONResponse):
        return key
    import time as _t

    return {"ok": True, "at": int(_t.time())}


@app.get("/workers")
def list_workers(request: Request, key=Depends(require("read"))):
    if isinstance(key, JSONResponse):
        return key
    out = []
    for w in db().execute("SELECT * FROM workers ORDER BY created_at").fetchall():
        running = db().execute("SELECT COUNT(*) FROM jobs WHERE worker_id=? AND status='running'",
                               (w["id"],)).fetchone()[0]
        out.append({**dict(w), "running_jobs": running})
    return {"data": out}


class JobIn(BaseModel):
    model_config = {"protected_namespaces": ()}
    modality: str = Field(max_length=16)
    model_id: str = Field(default="", max_length=64)
    workflow_id: str = Field(default="", max_length=64)
    prompt: str = Field(default="", max_length=2000)
    params: dict = Field(default_factory=dict)
    seed: int = Field(default=0, ge=0)
    priority: int = Field(default=0, ge=0, le=100)


@app.post("/jobs", status_code=201)
def submit_job(body: JobIn, request: Request, key=Depends(require("write")),
               idempotency_key: str = Header(default="", alias="Idempotency-Key")):
    if isinstance(key, JSONResponse):
        return key
    if body.modality not in MODALITIES:
        return problem(request, 422, "Unprocessable", f"modality '{body.modality}' unsupported")
    conn = db()
    if not idempotency_key:
        idempotency_key = None
    if idempotency_key:
        dup = conn.execute("SELECT * FROM jobs WHERE idem=?", (idempotency_key,)).fetchone()
        if dup is not None:
            return {"id": dup["id"], "status": dup["status"], "deduplicated": True}
    import json as _j
    from .workflow_runtime import compile_workflow
    try:
        prompt, seed, parameters, workflow = compile_workflow(conn, body.workflow_id, body.modality, body.prompt, body.seed, body.params)
    except (ValueError, TypeError, KeyError) as error:
        return problem(request, 422, "Invalid Workflow", str(error))
    revision = conn.execute("SELECT rev,params FROM model_revisions WHERE model_id=? ORDER BY rev DESC LIMIT 1", (body.model_id,)).fetchone() if body.model_id else None
    pinned_model = {"revision": revision["rev"], "params": _j.loads(revision["params"])} if revision else None
    need = 0
    if body.model_id:
        m = conn.execute("SELECT vram_mb FROM models WHERE id=?", (body.model_id,)).fetchone()
        if m is None:
            return problem(request, 404, "Not Found", "model")
        need = m["vram_mb"]
    cands = sched.eligible_workers(conn, body.modality, need)
    if not cands:
        return problem(request, 422, "Unprocessable",
                       f"no eligible worker for modality '{body.modality}' with {need} MB")
    import json as _j
    import secrets as _s
    import threading as _th
    import time as _t

    jid = "job_" + _s.token_hex(6)
    conn.execute("INSERT INTO jobs(id, workflow_id, modality, model_id, spec, status, priority, seed, idem, created_at, updated_at)"
                 " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                 (jid, body.workflow_id, body.modality, body.model_id,
                  _j.dumps({"prompt": prompt, "params": parameters, "workflow": workflow, "model": pinned_model}),
                  "queued", body.priority, seed, idempotency_key, int(_t.time()), int(_t.time())))
    conn.commit()
    cur = conn.execute("UPDATE jobs SET status='running', worker_id=?, updated_at=? WHERE id=? AND status='queued'",
                       (cands[0]["id"], int(_t.time()), jid))
    conn.commit()
    if cur.rowcount == 0:
        return {"id": jid, "status": "queued"}
    store.audit(conn, key.get("id", ""), "job.submit", jid)
    import os as _os

    db_path = _os.path.join(_os.environ.get("DATA_DIR", config.DATA_DIR), "omni.db")
    t = _th.Thread(target=sched._monitor,
                   args=(db_path, jid, config.JOB_TIMEOUT_SECS, _base_dir(), config.FFMPEG_BIN),
                   daemon=True)
    t.start()
    return {"id": jid, "status": "running", "worker_id": cands[0]["id"]}


@app.get("/jobs/{jid}")
def get_job(jid: str, request: Request, key=Depends(require("read"))):
    if isinstance(key, JSONResponse):
        return key
    j = db().execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
    if j is None:
        return problem(request, 404, "Not Found", "job")
    return dict(j)


@app.post("/jobs/{jid}/cancel")
def cancel_job(jid: str, request: Request, key=Depends(require("write"))):
    if isinstance(key, JSONResponse):
        return key
    import time as _t

    conn = db()
    j = conn.execute("SELECT status FROM jobs WHERE id=?", (jid,)).fetchone()
    if j is None:
        return problem(request, 404, "Not Found", "job")
    if j["status"] not in ("queued", "running"):
        return problem(request, 409, "Conflict", f"job already {j['status']}")
    conn.execute("UPDATE jobs SET status='cancelled', updated_at=? WHERE id=?", (int(_t.time()), jid))
    conn.commit()
    sched.emit(conn, jid, "status", {"to": "cancelled"})
    return {"id": jid, "status": "cancelled"}


@app.get("/jobs/{jid}/events")
def job_events(jid: str, request: Request, key=Depends(require("read")), cursor: int = 0, limit: int = 50):
    if isinstance(key, JSONResponse):
        return key
    if db().execute("SELECT id FROM jobs WHERE id=?", (jid,)).fetchone() is None:
        return problem(request, 404, "Not Found", "job")
    import json as _j

    rows = db().execute("SELECT seq, type, payload, at FROM job_events WHERE job_id=? AND seq>? ORDER BY seq LIMIT ?",
                        (jid, max(0, cursor), max(1, min(limit, 200)))).fetchall()
    return {"data": [{**dict(r), "payload": _j.loads(r["payload"])} for r in rows],
            "next_cursor": rows[-1]["seq"] if rows else cursor}


class GenIn(BaseModel):
    model_config = {"protected_namespaces": ()}
    model_id: str = Field(default="", max_length=64)
    workflow_id: str = Field(default="", max_length=64)
    prompt: str = Field(default="", max_length=2000)
    params: dict = Field(default_factory=dict)
    seed: int = Field(default=0, ge=0)
    priority: int = Field(default=0, ge=0, le=100)


def _submit_generate(modality: str, body: GenIn, request: Request, key, idempotency_key: str):
    if modality not in MODALITIES:
        return problem(request, 422, "Unprocessable", f"modality '{modality}' unsupported")
    job = JobIn(modality=modality, model_id=body.model_id, workflow_id=body.workflow_id,
                prompt=body.prompt, params=body.params, seed=body.seed, priority=body.priority)
    return submit_job(job, request, key, idempotency_key)


@app.post("/generate/{modality}", status_code=201)
def generate(modality: str, body: GenIn, request: Request, key=Depends(require("write")),
             idempotency_key: str = Header(default="", alias="Idempotency-Key")):
    if isinstance(key, JSONResponse):
        return key
    return _submit_generate(modality, body, request, key, idempotency_key)


@app.get("/outputs/{oid}")
def get_output(oid: str, request: Request, key=Depends(require("read"))):
    if isinstance(key, JSONResponse):
        return key
    o = db().execute("SELECT * FROM outputs WHERE id=?", (oid,)).fetchone()
    if o is None:
        return problem(request, 404, "Not Found", "output")
    return dict(o)


@app.get("/assets")
def list_assets(request: Request, key=Depends(require("read"))):
    if isinstance(key, JSONResponse):
        return key
    return {"data": [dict(r) for r in db().execute(
        "SELECT id, sha256, modality, bytes, mime, created_at FROM assets ORDER BY created_at").fetchall()]}


@app.get("/assets/{aid}/download")
def download_asset(aid: str, request: Request, exp: int = 0, sig: str = ""):
    conn = db()
    a = conn.execute("SELECT * FROM assets WHERE id=?", (aid,)).fetchone()
    if a is None:
        return problem(request, 404, "Not Found", "asset")
    if not assets_.verify(aid, exp, sig, config.SIGNING_SECRET):
        return problem(request, 403, "Forbidden", "invalid or expired signature")
    try:
        path = assets_.asset_path(_base_dir(), a["sha256"])
    except ValueError as e:
        return problem(request, 400, "Bad Request", str(e))
    from fastapi.responses import FileResponse

    return FileResponse(path, media_type=a["mime"], filename=f"{aid}")


@app.delete("/assets/{aid}", status_code=200)
def delete_asset(aid: str, request: Request, key=Depends(require("manage"))):
    if isinstance(key, JSONResponse):
        return key
    import os as _os

    conn = db()
    a = conn.execute("SELECT * FROM assets WHERE id=?", (aid,)).fetchone()
    if a is None:
        return problem(request, 404, "Not Found", "asset")
    if conn.execute("SELECT COUNT(*) FROM outputs WHERE asset_id=?", (aid,)).fetchone()[0] > 0:
        return problem(request, 409, "Conflict", "asset referenced by outputs (retention)")
    try:
        _os.remove(assets_.asset_path(_base_dir(), a["sha256"]))
    except OSError:
        pass
    conn.execute("DELETE FROM assets WHERE id=?", (aid,))
    conn.commit()
    store.audit(conn, key.get("id", ""), "asset.delete", aid)
    return {"id": aid, "deleted": True}


@app.get("/signed/{aid}")
def signed_url(aid: str, request: Request, key=Depends(require("read"))):
    if isinstance(key, JSONResponse):
        return key
    if db().execute("SELECT id FROM assets WHERE id=?", (aid,)).fetchone() is None:
        return problem(request, 404, "Not Found", "asset")
    import time as _t

    exp = int(_t.time()) + config.SIGNED_URL_TTL
    return {"url": f"/assets/{aid}/download?exp={exp}&sig={assets_.sign(aid, exp, config.SIGNING_SECRET)}",
            "expires_at": exp}


@app.get("/jobs")
def list_jobs(request: Request, key=Depends(require("read")), status: str = "", limit: int = 50):
    if isinstance(key, JSONResponse):
        return key
    q = "SELECT id, modality, status, worker_id, priority, seed, created_at FROM jobs"
    args: list = []
    if status:
        q += " WHERE status=?"
        args.append(status)
    q += " ORDER BY created_at DESC LIMIT ?"
    args.append(max(1, min(limit, 200)))
    return {"data": [dict(r) for r in db().execute(q, args).fetchall()]}


class BenchIn(BaseModel):
    model_config = {"protected_namespaces": ()}
    modality: str = Field(max_length=16)
    model_id: str = Field(default="", max_length=64)
    prompt: str = Field(default="", max_length=2000)
    params: dict = Field(default_factory=dict)
    seed: int = Field(default=0, ge=0)


@app.post("/benchmarks", status_code=201)
def run_benchmark(body: BenchIn, request: Request, key=Depends(require("write"))):
    if isinstance(key, JSONResponse):
        return key
    if body.modality not in MODALITIES:
        return problem(request, 422, "Unprocessable", f"modality '{body.modality}' unsupported")
    conn = db()
    need, lic = 0, "demo"
    if body.model_id:
        m = conn.execute("SELECT vram_mb, license FROM models WHERE id=?", (body.model_id,)).fetchone()
        if m is None:
            return problem(request, 404, "Not Found", "model")
        need, lic = m["vram_mb"], m["license"]
    if not sched.eligible_workers(conn, body.modality, need):
        return problem(request, 422, "Unprocessable", "no eligible worker for benchmark")
    import secrets as _s
    import time as _t

    # A benchmark is a pinned generation job; the run records wall time + outputs.
    job = JobIn(modality=body.modality, model_id=body.model_id, prompt=body.prompt,
                params=body.params, seed=body.seed)
    idem = f"bench-{_s.token_hex(8)}"
    sub = submit_job(job, request, key, idem)
    if isinstance(sub, JSONResponse):
        return sub
    rid = "bench_" + _s.token_hex(6)
    conn.execute("INSERT INTO benchmark_runs(id, model_id, modality, prompt, seed, status, hardware, created_at, updated_at)"
                 " VALUES(?,?,?,?,?,?,?, ?,?)",
                 (rid, body.model_id, body.modality, body.prompt, body.seed, "running",
                  benchplug.hardware_label(), int(_t.time()), int(_t.time())))
    conn.commit()
    t0 = _t.time()
    jid = sub["id"]
    terminal = None
    for _ in range(max(1, config.JOB_TIMEOUT_SECS * 2)):
        st = conn.execute("SELECT status FROM jobs WHERE id=?", (jid,)).fetchone()["status"]
        if st in ("succeeded", "failed", "cancelled"):
            terminal = st
            break
        _t.sleep(0.5)
    wall_ms = int((_t.time() - t0) * 1000)
    if terminal != "succeeded":
        conn.execute("UPDATE benchmark_runs SET status='failed', failure=?, updated_at=? WHERE id=?",
                     (f"job {terminal}", int(_t.time()), rid))
        conn.commit()
        return problem(request, 502, "Bad Gateway", f"benchmark job {terminal}")
    out = conn.execute("SELECT asset_id FROM outputs WHERE job_id=?", (jid,)).fetchone()
    a = conn.execute("SELECT bytes FROM assets WHERE id=?", (out["asset_id"],)).fetchone()
    conn.execute("INSERT INTO benchmark_samples(run_id, wall_ms, output_bytes, at) VALUES(?,?,?,?)",
                 (rid, wall_ms, a["bytes"], int(_t.time())))
    conn.execute("UPDATE benchmark_runs SET status='succeeded', wall_ms=?, output_bytes=?,"
                 " vram_reported_mb=?, updated_at=? WHERE id=?",
                 (wall_ms, a["bytes"], need, int(_t.time()), rid))
    conn.commit()
    store.audit(conn, key.get("id", ""), "benchmark.run", rid)
    return {"id": rid, "status": "succeeded", "wall_ms": wall_ms, "output_bytes": a["bytes"],
            "vram_reported_mb": need, "vram_note": "declared by model registry (no NVML on this host)",
            "hardware": benchplug.hardware_label(), "license": lic, "job_id": jid}


@app.get("/benchmarks")
def list_benchmarks(request: Request, key=Depends(require("read"))):
    if isinstance(key, JSONResponse):
        return key
    return {"data": [dict(r) for r in db().execute(
        "SELECT * FROM benchmark_runs ORDER BY created_at DESC LIMIT 100").fetchall()]}


class PluginIn(BaseModel):
    manifest: dict = Field(default_factory=dict)


@app.post("/plugins/install", status_code=201)
def install_plugin(body: PluginIn, request: Request, key=Depends(require("manage"))):
    if isinstance(key, JSONResponse):
        return key
    ok, note = benchplug.check_manifest(body.manifest)
    if not ok:
        return problem(request, 422, "Unprocessable", note)
    import json as _j
    import secrets as _s
    import time as _t

    conn = db()
    name, ver = body.manifest["name"], body.manifest["version"]
    row = conn.execute("SELECT id FROM plugins WHERE name=?", (name,)).fetchone()
    if row is None:
        pid = "plg_" + _s.token_hex(6)
        conn.execute("INSERT INTO plugins(id, name, created_at) VALUES(?,?,?)", (pid, name, int(_t.time())))
    else:
        pid = row["id"]
    if conn.execute("SELECT version FROM plugin_versions WHERE plugin_id=? AND version=?",
                    (pid, ver)).fetchone() is not None:
        return problem(request, 409, "Conflict", f"plugin {name} v{ver} already installed")
    conn.execute("INSERT INTO plugin_versions(plugin_id, version, manifest, created_at) VALUES(?,?,?,?)",
                 (pid, ver, _j.dumps(body.manifest), int(_t.time())))
    conn.commit()
    store.audit(conn, key.get("id", ""), "plugin.install", f"{name}@{ver}")
    return {"id": pid, "name": name, "version": ver, "status": "installed"}


@app.get("/plugins")
def list_plugins(request: Request, key=Depends(require("read"))):
    if isinstance(key, JSONResponse):
        return key
    out = []
    for p in db().execute("SELECT * FROM plugins ORDER BY created_at").fetchall():
        vers = [r["version"] for r in db().execute(
            "SELECT version FROM plugin_versions WHERE plugin_id=? ORDER BY created_at", (p["id"],)).fetchall()]
        out.append({**dict(p), "versions": vers})
    return {"data": out}


@app.get("/outputs")
def list_outputs(request: Request, key=Depends(require("read")), job_id: str = ""):
    if isinstance(key, JSONResponse):
        return key
    q = "SELECT * FROM outputs ORDER BY created_at DESC LIMIT 100"
    args: list = []
    if job_id:
        q = "SELECT * FROM outputs WHERE job_id=? ORDER BY created_at DESC LIMIT 100"
        args = [job_id]
    return {"data": [dict(r) for r in db().execute(q, args).fetchall()]}


@app.get("/settings")
def get_settings(request: Request, key=Depends(require("read"))):
    if isinstance(key, JSONResponse):
        return key
    return {
        "rate_limit_rpm": config.RATE_LIMIT_RPM,
        "body_limit_bytes": config.BODY_LIMIT_BYTES,
        "job_timeout_secs": config.JOB_TIMEOUT_SECS,
        "signed_url_ttl_secs": config.SIGNED_URL_TTL,
        "ffmpeg": config.FFMPEG_BIN,
        "gpu": "none-declared (no NVML on this host)",
        "retention": "assets referenced by outputs are retained (409 on delete); unreferenced assets may be deleted by managers",
    }




@app.delete("/keys/{kid}", status_code=200)
def revoke_key(kid: str, request: Request, key=Depends(require("manage"))):
    if isinstance(key, JSONResponse):
        return key
    conn = db()
    if conn.execute("SELECT id FROM api_keys WHERE id=?", (kid,)).fetchone() is None:
        return problem(request, 404, "Not Found", "key")
    if conn.execute("SELECT COUNT(*) FROM api_keys WHERE revoked=0").fetchone()[0] <= 1:
        return problem(request, 409, "Conflict", "cannot revoke the last active key")
    conn.execute("UPDATE api_keys SET revoked=1 WHERE id=?", (kid,))
    conn.commit()
    store.audit(conn, key.get("id", ""), "key.revoke", kid)
    return {"id": kid, "revoked": True}


@app.post("/jobs/{jid}/retry", status_code=201)
def retry_job(jid: str, request: Request, key=Depends(require("write"))):
    if isinstance(key, JSONResponse):
        return key
    job = db().execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
    if not job:
        return problem(request, 404, "Not Found", "job")
    if job["status"] not in ("failed", "cancelled"):
        return problem(request, 409, "Conflict", "Only failed or cancelled jobs can be retried")
    import json
    spec = json.loads(job["spec"])
    return submit_job(JobIn(modality=job["modality"], model_id=job["model_id"],
                            prompt=spec.get("prompt", ""), params=spec.get("params", {}),
                            seed=job["seed"], priority=job["priority"]), request, key, None)


@app.get("/runtime")
def runtime_status(request: Request, key=Depends(require("read"))):
    if isinstance(key, JSONResponse): return key
    import importlib.util, os, json, platform, shutil
    from pathlib import Path
    from .hardware import memory_bytes
    from .model_setup import PRESETS
    root=Path(os.getenv("HF_HOME",str(Path(os.getenv("DATA_DIR",config.DATA_DIR))/"models")))
    models={}
    for modality,preset in PRESETS.items():
        filename=root/(modality+"-installed.json")
        models[modality]={**preset,"installed":filename.exists()}
        if filename.exists():
            manifest=json.loads(filename.read_text());models[modality]["revision"]=manifest.get("revision")
    return {"backend":os.getenv("MEDIA_BACKEND","demo"),"platform":platform.system(),"memoryBytes":memory_bytes(),"diffusersInstalled":importlib.util.find_spec("diffusers") is not None,"speechAvailable":bool(shutil.which("espeak-ng") or shutil.which("say")),"models":models}
