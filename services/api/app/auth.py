"""API keys + roles. Hashed at rest, reveal-once, first key bootstraps owner."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
import time

ROLES: dict[str, list[str]] = {
    "owner": ["manage", "write", "read"],
    "admin": ["manage", "write", "read"],
    "member": ["write", "read"],
    "viewer": ["read"],
}

VALID_ROLES = tuple(ROLES)


def hash_key(raw: str) -> str:
    return hashlib.sha256(("omni-key:" + raw).encode()).hexdigest()


def new_raw_key() -> str:
    return "os_" + secrets.token_hex(24)


def bootstrap_owner(conn: sqlite3.Connection) -> dict | None:
    if conn.execute("SELECT COUNT(*) FROM api_keys").fetchone()[0] > 0:
        return None
    raw = new_raw_key()
    conn.execute(
        "INSERT INTO api_keys(id, prefix, key_hash, role, scopes, created_at) VALUES(?,?,?,?,?,?)",
        ("key_" + secrets.token_hex(6), raw[:9], hash_key(raw), "owner", "manage,write,read", int(time.time())),
    )
    conn.commit()
    return {"api_key": raw, "prefix": raw[:9], "role": "owner", "scopes": ["manage", "write", "read"]}


def lookup(conn: sqlite3.Connection, raw: str) -> dict | None:
    if not raw:
        return None
    for row in conn.execute("SELECT id, prefix, key_hash, role, scopes, revoked FROM api_keys WHERE prefix=?",
                            (raw[:9],)):
        if row["revoked"]:
            continue
        if hmac.compare_digest(hash_key(raw), row["key_hash"]):
            return {"id": row["id"], "role": row["role"], "scopes": (row["scopes"] or "").split(",")}
    return None


def allows(key: dict | None, scope: str) -> bool:
    return key is not None and scope in key.get("scopes", [])
