"""Deterministic demo adapters (labeled) + real FFmpeg for video.

Every adapter is a pure function of (seed, params): same inputs → byte-identical
outputs. Prompt text steers the output deterministically (hash-derived), which is
honest steering, not generation. Real diffusion backends are queued.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import struct
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw


def seed_int(seed: int, salt: str) -> int:
    return int(hashlib.sha256(f"{seed}:{salt}".encode()).hexdigest(), 16)


def render_image(prompt: str, seed: int, width: int = 512, height: int = 512) -> bytes:
    h = seed_int(seed, prompt)
    rng = np.random.default_rng(h % (2**32))
    base = np.zeros((height, width, 3), dtype=np.uint8)
    for y in range(height):
        t = y / max(1, height - 1)
        base[y, :, 0] = (h >> 16) & 255
        base[y, :, 1] = int(((h >> 8) & 255) * (0.3 + 0.7 * t))
        base[y, :, 2] = int((h & 255) * (0.7 + 0.3 * (1 - t)))
    img = Image.fromarray(base, "RGB")
    d = ImageDraw.Draw(img)
    for i in range(3 + h % 4):
        x0, y0 = int(rng.integers(0, width)), int(rng.integers(0, height))
        r = int(rng.integers(20, min(width, height) // 3))
        d.ellipse([x0 - r, y0 - r, x0 + r, y0 + r],
                  outline=(int(rng.integers(0, 255)), int(rng.integers(0, 255)), int(rng.integers(0, 255))),
                  width=3)
    import io as _io

    buf = _io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def render_audio(prompt: str, seed: int, seconds: float = 2.0, rate: int = 44100) -> bytes:
    h = seed_int(seed, prompt)
    n = int(seconds * rate)
    t = np.arange(n) / rate
    f1, f2 = 220 + (h % 220), 330 + ((h >> 8) % 330)
    sig = 0.5 * np.sin(2 * math.pi * f1 * t) + 0.3 * np.sin(2 * math.pi * f2 * t)
    sig = (sig / np.max(np.abs(sig)) * 32767).astype(np.int16)
    import io as _io

    buf = _io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(sig.tobytes())
    return buf.getvalue()


def render_gltf(prompt: str, seed: int) -> bytes:
    h = seed_int(seed, prompt)
    doc = {
        "asset": {"version": "2.0", "generator": "omnistudio-demo-adapter"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": f"seed-{seed}"}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
        "materials": [{"pbrMetallicRoughness": {
            "baseColorFactor": [((h >> 16) & 255) / 255, ((h >> 8) & 255) / 255, (h & 255) / 255, 1.0]}}],
        "extras": {"prompt": prompt[:200], "demo": True},
    }
    return json.dumps(doc, sort_keys=True).encode()


def frames_to_mp4(frames: list[bytes], fps: int, ffmpeg_bin: str, out_path: str) -> dict:
    """Real FFmpeg encode from PNG frames. Raises RuntimeError with stderr tail."""
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        for i, fr in enumerate(frames):
            with open(os.path.join(td, f"f{i:04d}.png"), "wb") as f:
                f.write(fr)
        cmd = [ffmpeg_bin, "-y", "-framerate", str(fps), "-i", os.path.join(td, "f%04d.png"),
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", out_path]
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if p.returncode != 0 or not os.path.exists(out_path):
            raise RuntimeError("ffmpeg failed: " + (p.stderr or "")[-500:])
    return {"frames": len(frames), "fps": fps}


def probe(path: str, ffprobe_bin: str) -> dict:
    p = subprocess.run([ffprobe_bin, "-v", "error", "-show_entries",
                        "format=duration,size:stream=codec_name,width,height",
                        "-of", "json", path], capture_output=True, text=True, timeout=30)
    if p.returncode != 0:
        raise RuntimeError("ffprobe failed: " + (p.stderr or "")[-300:])
    return json.loads(p.stdout or "{}")
