"""Problem-details envelope + correlation IDs."""
from __future__ import annotations

import uuid

from fastapi import Request
from fastapi.responses import JSONResponse


def cid(request: Request | None = None) -> str:
    if request is not None:
        v = request.headers.get("X-Request-ID", "").strip()
        if v:
            return v[:64]
    return uuid.uuid4().hex[:16]


def problem(request: Request, status: int, title: str, detail: str) -> JSONResponse:
    c = cid(request)
    slug = title.lower().replace(" ", "-")
    return JSONResponse(
        status_code=status,
        content={"type": f"https://omnistudio.local/problems/{slug}", "title": title,
                 "status": status, "detail": detail, "instance": c},
        headers={"X-Request-ID": c},
    )
