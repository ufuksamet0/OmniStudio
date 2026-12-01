"""Media stub-safety: demo backend must stay fully procedural (no network,
no provider) for all modalities incl. model3d; live mesh path untouched."""
import socket

import app.main as m


def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("ASSET_DIR", raising=False)
    monkeypatch.delenv("MEDIA_BACKEND", raising=False)
    monkeypatch.delenv("AI_MODE", raising=False)
    m._conn = None
    m._RL["buckets"] = {}
    from fastapi.testclient import TestClient
    c = TestClient(m.app)
    key = c.post("/keys", json={}).json()["api_key"]
    return c, {"X-API-Key": key}


def wait_job(c, h, jid, timeout=90):
    import time
    for _ in range(int(timeout / 0.5)):
        j = c.get(f"/jobs/{jid}", headers=h).json()
        if j["status"] in ("succeeded", "failed", "cancelled"):
            return j
        time.sleep(0.5)
    raise TimeoutError(jid)


def test_demo_modalities_no_network(tmp_path, monkeypatch):
    # block raw sockets: any provider/diffusers download attempt fails loudly
    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: (_ for _ in ()).throw(AssertionError("network used in stub mode")))
    c, h = fresh(tmp_path, monkeypatch)
    wid = c.post("/workers", json={"name": "w1", "capabilities": ["image", "audio", "model3d"],
                                   "vram_mb": 8000}, headers=h).json()["id"]
    assert wid
    for modality, params in (("image", {"width": 64, "height": 64}),
                             ("audio", {"seconds": 0.5}), ("model3d", {})):
        mid = c.post("/models", json={"name": f"{modality}-demo", "modality": modality,
                                      "license": "demo", "vram_mb": 2000}, headers=h).json()["id"]
        j = c.post(f"/generate/{modality}", json={"model_id": mid, "prompt": "stub bench",
                                                  "seed": 7, "params": params}, headers=h).json()
        done = wait_job(c, h, j["id"])
        assert done["status"] == "succeeded", done
