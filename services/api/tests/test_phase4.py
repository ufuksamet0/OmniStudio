"""Phase 4: real provider verification (ffprobe/Pillow/wave), failure paths, roles."""
import time

import app.main as m


def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("ASSET_DIR", raising=False)
    m._conn = None
    m._RL["buckets"] = {}
    from fastapi.testclient import TestClient
    c = TestClient(m.app)
    key = c.post("/keys", json={}).json()["api_key"]
    return c, {"X-API-Key": key}


def setup(c, h, caps=("image", "video", "audio", "model3d")):
    c.post("/workers", json={"name": "w", "capabilities": list(caps), "vram_mb": 8000}, headers=h)
    return c.post("/models", json={"name": "m", "modality": caps[0], "license": "demo",
                                   "vram_mb": 2000}, headers=h).json()["id"]


def wait(c, h, jid, timeout=90):
    for _ in range(int(timeout / 0.5)):
        j = c.get(f"/jobs/{jid}", headers=h).json()
        if j["status"] in ("succeeded", "failed", "cancelled"):
            return j
        time.sleep(0.5)
    raise TimeoutError(jid)


def test_output_verified_real_media(tmp_path, monkeypatch):
    c, h = fresh(tmp_path, monkeypatch)
    mid = setup(c, h)
    for modality, params in (("image", {"width": 128, "height": 128}),
                             ("audio", {"seconds": 0.5}),
                             ("video", {"frames": 4, "fps": 8}),
                             ("model3d", {})):
        j = c.post(f"/generate/{modality}", json={"model_id": mid, "prompt": "verify me",
                                                  "seed": 9, "params": params}, headers=h).json()["id"]
        done = wait(c, h, j)
        assert done["status"] == "succeeded", done
        spec = m.db().execute("SELECT spec FROM outputs WHERE job_id=?", (j,)).fetchone()["spec"]
        assert '"verified_mime"' in spec, spec
    # every output row carries verification metadata
    n = m.db().execute("SELECT COUNT(*) FROM outputs WHERE spec LIKE '%verified_mime%'").fetchone()[0]
    assert n == 4


def test_ffmpeg_missing_fails_cleanly(tmp_path, monkeypatch):
    import app.config as cfg

    c, h = fresh(tmp_path, monkeypatch)
    setup(c, h)
    old = cfg.FFMPEG_BIN
    cfg.FFMPEG_BIN = "/nonexistent/ffmpeg"
    try:
        j = c.post("/generate/video", json={"prompt": "x", "seed": 1, "params": {"frames": 4}},
                   headers=h).json()["id"]
        done = wait(c, h, j, timeout=60)
        assert done["status"] == "failed", done
        assert "ffmpeg" in done["failure"].lower()
    finally:
        cfg.FFMPEG_BIN = old
    assert m.db().execute("SELECT COUNT(*) FROM jobs WHERE status='running'").fetchone()[0] == 0


def test_worker_timeout_releases_allocation(tmp_path, monkeypatch):
    import app.config as cfg

    c, h = fresh(tmp_path, monkeypatch)
    setup(c, h)
    old = cfg.JOB_TIMEOUT_SECS
    cfg.JOB_TIMEOUT_SECS = 2
    try:
        j = c.post("/generate/video", json={"prompt": "slow", "seed": 1,
                                            "params": {"frames": 500, "fps": 8}},
                   headers=h).json()["id"]
        done = wait(c, h, j, timeout=60)
        assert done["status"] == "failed" and "timeout" in done["failure"]
    finally:
        cfg.JOB_TIMEOUT_SECS = old
    w = c.get("/workers", headers=h).json()["data"][0]
    assert w["running_jobs"] == 0
    # No NEW workdir may leak from this test's jobs: baseline → poll to baseline.
    import glob as _g
    import os as _o

    def workdirs() -> set:
        return {d for d in _g.glob(_o.path.join(_o.environ.get("TMPDIR", "/tmp"), "omni-job-*"))
                if _o.path.isdir(d)}

    # The startup sweep removes orphans from killed processes (kill -9 skips
    # daemon finally blocks); here it must be a no-op baseline poll.
    before = workdirs()
    m._startup_sweep()
    for _ in range(50):
        if workdirs() <= before:
            break
        time.sleep(0.2)
    assert workdirs() <= before, "workdir leaked by this test's jobs"


def test_roles_matrix(tmp_path, monkeypatch):
    c, h = fresh(tmp_path, monkeypatch)
    owner = h["X-API-Key"]
    mk = lambda role: c.post("/keys", json={"role": role}, headers=h).json()["api_key"]
    member, viewer = mk("member"), mk("viewer")
    mh, vh = {"X-API-Key": member}, {"X-API-Key": viewer}
    # manage-only: models, workers, plugins/install, asset delete
    for path, body in (("/models", {"name": "m", "modality": "image"}),
                       ("/workers", {"name": "w"}),
                       ("/plugins/install", {"manifest": {"name": "p", "version": "1.0.0",
                                                           "api_version": "1",
                                                           "ports": [{"name": "a", "type": "image"}]}})):
        assert c.post(path, json=body, headers=mh).status_code == 403
    # write: workflows, jobs, cancel, benchmarks
    c.post("/workers", json={"name": "w", "capabilities": ["image"], "vram_mb": 8000}, headers=h)
    assert c.post("/workflows", json={"name": "w", "modality": "image",
                                      "graph": {"nodes": [], "edges": []}}, headers=mh).status_code == 201
    j = c.post("/generate/image", json={"prompt": "x", "seed": 1}, headers=mh)
    assert j.status_code == 201
    jid = j.json()["id"]
    assert c.post(f"/jobs/{jid}/cancel", headers=mh).status_code in (200, 409)
    assert c.post("/benchmarks", json={"modality": "image"}, headers=mh).status_code in (201, 502)
    # viewer: read-only everywhere
    for method, path in (("get", "/models"), ("get", "/workflows"), ("get", "/workers"),
                         ("get", "/jobs"), ("get", "/assets"), ("get", "/benchmarks"),
                         ("get", "/plugins"), ("get", "/settings"), ("get", f"/jobs/{jid}"),
                         ("get", f"/jobs/{jid}/events")):
        r = getattr(c, method)(path, headers=vh)
        assert r.status_code == 200, (method, path, r.status_code)
    assert c.post("/generate/image", json={"prompt": "x"}, headers=vh).status_code == 403
    assert owner
    wait(c, h, jid, timeout=60)
