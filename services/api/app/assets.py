"""Content-addressed assets + signed expiring downloads. No executables, path jail."""
from __future__ import annotations

import hashlib
import hmac
import os
import time

ALLOWED_MIME = {"image/png", "audio/wav", "video/mp4", "model/gltf+json", "image/jpeg"}


def asset_dir(base: str) -> str:
    d = os.path.join(base, "assets")
    os.makedirs(d, exist_ok=True)
    return d


def store_asset(conn, base: str, data: bytes, mime: str, modality: str, provenance: dict) -> dict:
    if mime not in ALLOWED_MIME:
        raise ValueError(f"mime '{mime}' not allowed (executables never stored)")
    digest = hashlib.sha256(data).hexdigest()
    row = conn.execute("SELECT id, refcount FROM assets WHERE sha256=?", (digest,)).fetchone()
    if row is not None:
        conn.execute("UPDATE assets SET refcount=refcount+1 WHERE id=?", (row["id"],))
        conn.commit()
        return {"id": row["id"], "sha256": digest, "deduped": True, "bytes": len(data)}
    import secrets as _s

    aid = "ast_" + _s.token_hex(6)
    sub = os.path.join(asset_dir(base), digest[:2])
    os.makedirs(sub, exist_ok=True)
    with open(os.path.join(sub, digest), "wb") as f:
        f.write(data)
    # Best-effort thumbnail for raster images.
    if mime in ("image/png", "image/jpeg"):
        try:
            from PIL import Image as _I

            im = _I.open(os.path.join(sub, digest))
            im.thumbnail((128, 128))
            im.save(os.path.join(sub, digest + ".thumb"))
        except Exception:
            pass
    import json as _j

    conn.execute("INSERT INTO assets(id, sha256, modality, bytes, mime, provenance, created_at)"
                 " VALUES(?,?,?,?,?,?,?)",
                 (aid, digest, modality, len(data), mime, _j.dumps(provenance), int(time.time())))
    conn.commit()
    return {"id": aid, "sha256": digest, "deduped": False, "bytes": len(data)}


def sign(asset_id: str, exp: int, secret: str) -> str:
    return hmac.new(secret.encode(), f"{asset_id}:{exp}".encode(), hashlib.sha256).hexdigest()


def verify(asset_id: str, exp: int, sig: str, secret: str) -> bool:
    if int(time.time()) > exp:
        return False
    return hmac.compare_digest(sign(asset_id, exp, secret), sig)


def asset_path(base: str, digest: str) -> str:
    p = os.path.realpath(os.path.join(asset_dir(base), digest[:2], digest))
    root = os.path.realpath(asset_dir(base))
    if not p.startswith(root + os.sep):
        raise ValueError("path escape")
    return p
