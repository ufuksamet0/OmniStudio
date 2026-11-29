"""OmniStudio FastAPI application (Phase 1: identity + health; slice grows here)."""
from __future__ import annotations

import time

from fastapi import Depends, FastAPI, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import auth, config, store
from .errors import cid, problem

app = FastAPI(title="OmniStudio", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["X-API-Key", "Authorization", "Content-Type", "X-Request-ID", "Idempotency-Key"],
    max_age=600,
)

_conn = None
_RL: dict = {"buckets": {}}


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
