"""Runtime configuration from environment."""
from __future__ import annotations

import os


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, str(default)))
    except ValueError:
        return default


ADDR = env("ADDR", ":8092")
DATABASE_URL = env("DATABASE_URL", "")
DATA_DIR = env("DATA_DIR", ".data")
ASSET_DIR = env("ASSET_DIR", "")
RATE_LIMIT_RPM = env_int("RATE_LIMIT_RPM", 300)
BODY_LIMIT_BYTES = env_int("BODY_LIMIT_BYTES", 4 * 1024 * 1024)
JOB_TIMEOUT_SECS = env_int("JOB_TIMEOUT_SECS", 120)
SIGNING_SECRET = env("SIGNING_SECRET", "dev-only-change-me")
SIGNED_URL_TTL = env_int("SIGNED_URL_TTL", 900)
FFMPEG_BIN = env("FFMPEG_BIN", "ffmpeg")
FFPROBE_BIN = env("FFPROBE_BIN", "ffprobe")
