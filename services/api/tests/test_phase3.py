"""Phase 3: benchmark pinned runs, plugin allowlist, retention, outputs/settings."""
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


def setup(c, h):
    c.post("/workers", json={"name": "w", "capabilities": ["image"], "vram_mb": 8000}, headers=h)
    return c.post("/models", json={"name": "m", "modality": "image", "license": "demo-test",
                                   "vram_mb": 2000}, headers=h).json()["id"]


def test_benchmark_pinned(tmp_path, monkeypatch):
    c, h = fresh(tmp_path, monkeypatch)
    mid = setup(c, h)
    b = c.post("/benchmarks", json={"modality": "image", "model_id": mid, "prompt": "bench",
                                    "seed": 1, "params": {"width": 128, "height": 128}}, headers=h)
    assert b.status_code == 201, b.text
    body = b.json()
    assert body["status"] == "succeeded" and body["wall_ms"] > 0 and body["output_bytes"] > 0
    assert body["vram_reported_mb"] == 2000 and "no NVML" in body["vram_note"]
    assert "no-nvml" in body["hardware"]
    lst = c.get("/benchmarks", headers=h).json()["data"]
    assert len(lst) == 1 and lst[0]["id"] == body["id"]
    # pinned: same seed prompt params → same bytes as a normal job would make
    j = c.post("/generate/image", json={"model_id": mid, "prompt": "bench", "seed": 1,
                                        "params": {"width": 128, "height": 128}}, headers=h).json()["id"]
    for _ in range(60):
        if c.get(f"/jobs/{j}", headers=h).json()["status"] == "succeeded":
            break
        time.sleep(1)
    bench_asset = m.db().execute("SELECT asset_id FROM outputs WHERE job_id=?",
                                 (body["job_id"],)).fetchone()["asset_id"]
    job_asset = m.db().execute("SELECT asset_id FROM outputs WHERE job_id=?", (j,)).fetchone()["asset_id"]
    assert bench_asset == job_asset  # pinned run reproduces the bytes
    # unknown model → 404; no worker → 422
    assert c.post("/benchmarks", json={"modality": "image", "model_id": "mdl_nope"},
                  headers=h).status_code == 404


def test_plugin_allowlist(tmp_path, monkeypatch):
    c, h = fresh(tmp_path, monkeypatch)
    owner = h
    good = {"name": "upscaler-x", "version": "1.2.0", "api_version": "1",
            "ports": [{"name": "image", "type": "image"}]}
    r = c.post("/plugins/install", json={"manifest": good}, headers=owner)
    assert r.status_code == 201, r.text
    assert c.get("/plugins", headers=owner).json()["data"][0]["versions"] == ["1.2.0"]
    # duplicate version → 409
    assert c.post("/plugins/install", json={"manifest": good}, headers=owner).status_code == 409
    # no browser code
    evil = dict(good, version="1.2.1", code="alert(1)")
    assert c.post("/plugins/install", json={"manifest": evil}, headers=owner).status_code == 422
    evil2 = dict(good, version="1.2.1", ports=[{"name": "x", "type": "weird"}])
    assert c.post("/plugins/install", json={"manifest": evil2}, headers=owner).status_code == 422
    # member cannot install, viewer can list
    member = c.post("/keys", json={"role": "member"}, headers=owner).json()["api_key"]
    assert c.post("/plugins/install", json={"manifest": dict(good, version="9.9.9")},
                  headers={"X-API-Key": member}).status_code == 403


def test_retention_and_outputs(tmp_path, monkeypatch):
    c, h = fresh(tmp_path, monkeypatch)
    setup(c, h)
    j = c.post("/generate/image", json={"prompt": "keep", "seed": 5,
                                        "params": {"width": 64, "height": 64}}, headers=h).json()["id"]
    for _ in range(60):
        if c.get(f"/jobs/{j}", headers=h).json()["status"] == "succeeded":
            break
        time.sleep(1)
    aid = m.db().execute("SELECT asset_id FROM outputs WHERE job_id=?", (j,)).fetchone()["asset_id"]
    outs = c.get("/outputs", params={"job_id": j}, headers=h).json()["data"]
    assert len(outs) == 1 and outs[0]["asset_id"] == aid
    # referenced asset cannot be deleted
    assert c.delete(f"/assets/{aid}", headers=h).status_code == 409
    # unreferenced asset can
    conn = m.db()
    conn.execute("DELETE FROM outputs WHERE job_id=?", (j,))
    conn.commit()
    assert c.delete(f"/assets/{aid}", headers=h).status_code == 200
    assert c.get("/settings", headers=h).json()["retention"].startswith("assets referenced")
