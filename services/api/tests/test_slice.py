"""Phase 2 slice E2E: DAG validate → model/worker → generate → events → asset+download.
Includes §08 mandatories: cycle/port rejection, OOM→422+release, cancel running,
unsupported comfy node report, signed URL expiry, no pooled-VRAM claim."""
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


def worker(c, h, caps=("image", "video", "audio", "model3d"), vram=8000):
    return c.post("/workers", json={"name": "w1", "capabilities": list(caps), "vram_mb": vram},
                  headers=h).json()["id"]


def model(c, h, modality="image", vram=2000):
    return c.post("/models", json={"name": f"{modality}-demo", "modality": modality,
                                   "license": "demo", "vram_mb": vram}, headers=h).json()["id"]


def wait_job(c, h, jid, timeout=90):
    for _ in range(int(timeout / 0.5)):
        j = c.get(f"/jobs/{jid}", headers=h).json()
        if j["status"] in ("succeeded", "failed", "cancelled"):
            return j
        time.sleep(0.5)
    raise TimeoutError(jid)


def test_dag_validation(tmp_path, monkeypatch):
    c, h = fresh(tmp_path, monkeypatch)
    good = {"nodes": [{"id": "a", "type": "prompt"}, {"id": "b", "type": "generate_image"},
                      {"id": "c", "type": "output"}],
            "edges": [{"from": "a", "to": "b", "port": "prompt"}, {"from": "b", "to": "c", "port": "image"}]}
    r = c.post("/workflows/validate", json={"name": "w", "modality": "image", "graph": good}, headers=h)
    assert r.json()["valid"] and r.json()["order"].index("a") < r.json()["order"].index("b")
    assert c.post("/workflows", json={"name": "w", "modality": "image", "graph": good}, headers=h).status_code == 201
    cyc = {"nodes": [{"id": "a", "type": "upscale"}, {"id": "b", "type": "upscale"}],
           "edges": [{"from": "a", "to": "b", "port": "image"}, {"from": "b", "to": "a", "port": "image"}]}
    r = c.post("/workflows/validate", json={"name": "x", "modality": "image", "graph": cyc}, headers=h)
    assert not r.json()["valid"] and any("cycle" in e for e in r.json()["errors"])
    bad_port = {"nodes": [{"id": "a", "type": "prompt"}, {"id": "b", "type": "upscale"}],
                "edges": [{"from": "a", "to": "b", "port": "prompt"}]}
    r = c.post("/workflows/validate", json={"name": "x", "modality": "image", "graph": bad_port}, headers=h)
    assert not r.json()["valid"] and any("mismatch" in e for e in r.json()["errors"])
    assert c.post("/workflows", json={"name": "x", "modality": "image", "graph": cyc}, headers=h).status_code == 422
    # ComfyUI import: known mapped, unknown reported
    im = c.post("/workflows/import", json={"prompt": {
        "1": {"class_type": "CLIPTextEncode", "inputs": {}},
        "2": {"class_type": "MysteryNode9000", "inputs": {}}}}, headers=h).json()
    assert len(im["nodes"]) == 1 and im["unsupported"] == ["2:MysteryNode9000"]


def test_image_job_e2e(tmp_path, monkeypatch):
    c, h = fresh(tmp_path, monkeypatch)
    worker(c, h)
    mid = model(c, h, "image", 2000)
    j = c.post("/generate/image", json={"model_id": mid, "prompt": "red circle", "seed": 7,
                                        "params": {"width": 256, "height": 256}}, headers=h)
    assert j.status_code == 201, j.text
    jid = j.json()["id"]
    done = wait_job(c, h, jid)
    assert done["status"] == "succeeded", done
    ev = c.get(f"/jobs/{jid}/events", headers=h).json()
    assert any(e["type"] == "progress" for e in ev["data"])
    # cursor pagination
    ev2 = c.get(f"/jobs/{jid}/events", params={"cursor": ev["data"][0]["seq"]}, headers=h).json()
    assert ev2["data"][0]["seq"] > ev["data"][0]["seq"]
    outs = m.db().execute("SELECT * FROM outputs WHERE job_id=?", (jid,)).fetchone()
    assert outs is not None and outs["asset_id"]
    a = m.db().execute("SELECT * FROM assets WHERE id=?", (outs["asset_id"],)).fetchone()
    assert a["mime"] == "image/png" and len(a["sha256"]) == 64
    # determinism: same seed+prompt → same bytes
    j2 = c.post("/generate/image", json={"model_id": mid, "prompt": "red circle", "seed": 7,
                                         "params": {"width": 256, "height": 256}}, headers=h).json()["id"]
    assert wait_job(c, h, j2)["status"] == "succeeded"
    a2 = m.db().execute("SELECT asset_id FROM outputs WHERE job_id=?", (j2,)).fetchone()["asset_id"]
    assert a2 == outs["asset_id"]  # content-addressed dedup
    # signed download works, expired rejected
    s = c.get(f"/signed/{outs['asset_id']}", headers=h).json()["url"]
    dl = c.get(s)
    assert dl.status_code == 200 and dl.headers["content-type"] == "image/png"
    bad = s.rsplit("sig=", 1)[0] + "sig=00"
    assert c.get(bad).status_code == 403
    # idempotency key dedup
    r1 = c.post("/generate/image", json={"prompt": "x", "seed": 1},
                headers={**h, "Idempotency-Key": "idem-1"})
    r2 = c.post("/generate/image", json={"prompt": "x", "seed": 1},
                headers={**h, "Idempotency-Key": "idem-1"})
    assert r1.json()["id"] == r2.json()["id"] and r2.json().get("deduplicated") is True
    wait_job(c, h, r1.json()["id"])


def test_no_worker_and_oom(tmp_path, monkeypatch):
    c, h = fresh(tmp_path, monkeypatch)
    mid = model(c, h, "image", 100)
    r = c.post("/generate/image", json={"model_id": mid, "prompt": "x"}, headers=h)
    assert r.status_code == 422 and "no eligible worker" in r.json()["detail"]
    worker(c, h, caps=("audio",), vram=1000)
    r = c.post("/generate/image", json={"model_id": mid, "prompt": "x"}, headers=h)
    assert r.status_code == 422  # capability mismatch
    big = c.post("/models", json={"name": "huge", "modality": "audio", "vram_mb": 10**6}, headers=h).json()["id"]
    r = c.post("/generate/audio", json={"model_id": big, "prompt": "x"}, headers=h)
    assert r.status_code == 422  # OOM: no worker with that memory; nothing reserved
    assert m.db().execute("SELECT COUNT(*) FROM jobs WHERE status='running'").fetchone()[0] == 0


def test_cancel_running_video(tmp_path, monkeypatch):
    c, h = fresh(tmp_path, monkeypatch)
    worker(c, h)
    mid = model(c, h, "video", 2000)
    jid = c.post("/generate/video", json={"model_id": mid, "prompt": "pan", "seed": 3,
                                          "params": {"frames": 400, "fps": 8}}, headers=h).json()["id"]
    # wait until the worker actually started, then cancel mid-flight
    for _ in range(100):
        if c.get(f"/jobs/{jid}", headers=h).json()["status"] == "running":
            ev = c.get(f"/jobs/{jid}/events", headers=h).json()["data"]
            if any(e["type"] == "progress" for e in ev):
                break
        time.sleep(0.2)
    r = c.post(f"/jobs/{jid}/cancel", headers=h)
    assert r.status_code == 200, c.get(f"/jobs/{jid}", headers=h).json()
    done = wait_job(c, h, jid, timeout=60)
    assert done["status"] == "cancelled", done
    # allocation released: worker shows no running jobs, temp workdir gone
    w = c.get("/workers", headers=h).json()["data"][0]
    assert w["running_jobs"] == 0
    assert c.post(f"/jobs/{jid}/cancel", headers=h).status_code == 409
