"""Phase 5: secret hygiene, audit, backup/restore script contract."""
import app.main as m


def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("ASSET_DIR", raising=False)
    m._conn = None
    m._RL["buckets"] = {}
    from fastapi.testclient import TestClient
    c = TestClient(m.app)
    key = c.post("/keys", json={}).json()["api_key"]
    return c, {"X-API-Key": key}, key


def test_secrets_never_leak(tmp_path, monkeypatch):
    c, h, raw = fresh(tmp_path, monkeypatch)
    lst = c.get("/keys", headers=h).json()["data"]
    assert all("api_key" not in r and "key_hash" not in r for r in lst)
    rows = m.db().execute("SELECT key_hash FROM api_keys").fetchall()
    assert all(raw not in r[0] for r in rows)
    audit = m.db().execute("SELECT action, ref FROM audit").fetchall()
    assert all(raw not in (r[0] + r[1]) for r in audit)
    bad = c.get("/models", headers={"X-API-Key": "os_" + "0" * 48})
    assert bad.status_code == 401 and "os_0000" not in bad.text
    # prompts are stored as job specs (functional), never in logs-as-secrets;
    # error paths must not echo them back
    r = c.post("/generate/nope", json={"prompt": "s3cr3t-prompt"}, headers=h)
    assert r.status_code == 422 and "s3cr3t-prompt" not in r.text


def test_audit_trail(tmp_path, monkeypatch):
    c, h, _ = fresh(tmp_path, monkeypatch)
    c.post("/models", json={"name": "m", "modality": "image"}, headers=h)
    c.post("/workers", json={"name": "w", "capabilities": ["image"]}, headers=h)
    acts = [r[0] for r in m.db().execute("SELECT action FROM audit").fetchall()]
    assert "model.create" in acts


def test_key_revoke(tmp_path, monkeypatch):
    c, h, raw = fresh(tmp_path, monkeypatch)
    second = c.post("/keys", json={"role": "admin"}, headers=h).json()
    assert c.delete(f"/keys/{second['id']}", headers=h).json()["revoked"] is True
    assert c.get("/models", headers={"X-API-Key": second["api_key"]}).status_code == 401
    # cannot revoke the last active key
    only = c.get("/keys", headers=h).json()["data"]
    active = [k for k in only if not k.get("revoked")]
    assert len(active) == 1
    assert c.delete(f"/keys/{active[0]['id']}", headers=h).status_code == 409
    assert c.delete("/keys/key_nope", headers=h).status_code == 404
