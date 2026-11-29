"""Phase 1: health, bootstrap+roles, guardrails, secret hygiene."""
import app.main as m


def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("QDRANT_URL", raising=False)
    m._conn = None
    m._RL["buckets"] = {}
    from fastapi.testclient import TestClient
    c = TestClient(m.app)
    return c


def test_health(tmp_path, monkeypatch):
    c = fresh(tmp_path, monkeypatch)
    r = c.get("/healthz")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    assert "X-Request-ID" in r.headers
    assert c.get("/readyz").json()["ffmpeg"] in (True, False)


def test_bootstrap_and_roles(tmp_path, monkeypatch):
    c = fresh(tmp_path, monkeypatch)
    owner = c.post("/keys", json={}).json()["api_key"]
    assert c.post("/keys", json={}).status_code == 401
    member = c.post("/keys", json={"role": "member"}, headers={"X-API-Key": owner}).json()["api_key"]
    viewer = c.post("/keys", json={"role": "viewer"}, headers={"X-API-Key": owner}).json()["api_key"]
    assert c.post("/keys", json={}, headers={"X-API-Key": viewer}).status_code == 403
    assert c.post("/keys", json={"role": "root"}, headers={"X-API-Key": owner}).status_code == 422
    assert c.get("/metrics", headers={"X-API-Key": member}).status_code == 200
    rows = m.db().execute("SELECT key_hash FROM api_keys").fetchall()
    assert all(owner not in r[0] for r in rows)
    lst = c.get("/keys", headers={"X-API-Key": owner}).json()["data"]
    assert all("key_hash" not in r and "api_key" not in r for r in lst)


def test_guardrails(tmp_path, monkeypatch):
    import app.config as cfg

    c = fresh(tmp_path, monkeypatch)
    old = cfg.RATE_LIMIT_RPM
    cfg.RATE_LIMIT_RPM = 3
    try:
        codes = [c.get("/healthz").status_code for _ in range(5)]
        assert 429 in codes
    finally:
        cfg.RATE_LIMIT_RPM = old
        m._RL["buckets"] = {}
    c.post("/keys", json={})
    big = "x" * (4 * 1024 * 1024 + 10)
    r = c.post("/keys", json={"name": big})
    assert r.status_code == 413
    r = c.get("/healthz")
    assert r.headers.get("X-Content-Type-Options") == "nosniff"
