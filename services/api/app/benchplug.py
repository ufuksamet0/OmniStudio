"""Benchmarks (pinned runs) + plugins (versioned manifest, allowlisted, no code)."""
from __future__ import annotations

import json
import platform
import re
import time

SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
KNOWN_PORTS = {"string", "int", "image", "audio", "video", "model3d"}
BANNED_KEYS = ("code", "script", "javascript", "url", "download", "binary", "exec")


def check_manifest(m: dict) -> tuple[bool, str]:
    for f in ("name", "version", "api_version", "ports"):
        if f not in m:
            return False, f"manifest missing '{f}'"
    if not SEMVER.match(str(m["version"])):
        return False, "version must be semver x.y.z"
    if str(m["api_version"]) != "1":
        return False, "api_version '1' only (this host)"
    ports = m["ports"] or []
    if not isinstance(ports, list) or not ports:
        return False, "ports must be a non-empty list"
    for p in ports:
        if not isinstance(p, dict) or p.get("name") is None or p.get("type") not in KNOWN_PORTS:
            return False, f"unknown port type: {p}"
    blob = json.dumps(m).lower()
    for b in BANNED_KEYS:
        if f'"{b}"' in blob:
            return False, f"manifest contains banned key '{b}' (no browser/remote code)"
    return True, "ok"


def hardware_label() -> str:
    return f"{platform.machine()}-no-nvml (VRAM declared, not measured)"
