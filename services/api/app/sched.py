"""Scheduler: capability + VRAM match, atomic reservation, background monitor.

Execution model (single node): submit() reserves a worker atomically and starts a
daemon thread that runs the adapter in an ISOLATED subprocess, streams progress
events, honours cancellation, enforces timeout, and always releases the
reservation + cleans the workdir on terminal state.
"""
from __future__ import annotations

import json
import os
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

TRANSITIONS = {
    "queued": ("running", "cancelled", "failed"),
    "running": ("succeeded", "failed", "cancelled"),
}


def _verify_bytes(data: bytes, mime: str) -> str | None:
    """Return a failure reason, or None when the bytes check out."""
    if mime == "image/png":
        try:
            from PIL import Image as _I
            import io as _io

            im = _I.open(_io.BytesIO(data))
            im.verify()
            if im.format != "PNG":
                return "output is not a PNG"
            return None
        except Exception as e:
            return f"PNG verification failed: {e}"
    if mime == "audio/wav":
        try:
            import io as _io
            import wave as _w

            with _w.open(_io.BytesIO(data), "rb") as w:
                if w.getnchannels() < 1 or w.getframerate() < 8000:
                    return "WAV header implausible"
            return None
        except Exception as e:
            return f"WAV verification failed: {e}"
    if mime == "video/mp4":
        import tempfile as _tf

        from . import adapters as _ad
        from . import config as _cfg

        try:
            with _tf.NamedTemporaryFile(suffix=".mp4", delete=False) as f:
                f.write(data)
                path = f.name
            info = _ad.probe(path, _cfg.FFPROBE_BIN)
            vstreams = [s for s in info.get("streams", []) if s.get("codec_name")]
            if not vstreams:
                return "ffprobe found no streams in MP4"
            return None
        except Exception as e:
            return f"ffprobe verification failed: {e}"
        finally:
            try:
                import os as _os

                _os.remove(path)
            except Exception:
                pass
    if mime == "model/gltf+json":
        try:
            import json as _j

            doc = _j.loads(data.decode("utf-8"))
            if doc.get("asset", {}).get("version") != "2.0":
                return "glTF asset.version is not 2.0"
            return None
        except Exception as e:
            return f"glTF verification failed: {e}"
    return f"unsupported mime '{mime}'"


def emit(conn: sqlite3.Connection, job_id: str, type: str, payload: dict) -> None:
    row = conn.execute("SELECT COALESCE(MAX(seq),0) FROM job_events WHERE job_id=?", (job_id,)).fetchone()
    conn.execute("INSERT INTO job_events(job_id, seq, type, payload, at) VALUES(?,?,?,?,?)",
                 (job_id, (row[0] or 0) + 1, type, json.dumps(payload), int(time.time())))
    conn.commit()


def transition(conn: sqlite3.Connection, job_id: str, to: str, failure: str = "") -> None:
    cur = conn.execute("SELECT status FROM jobs WHERE id=?", (job_id,)).fetchone()
    if cur is None:
        raise KeyError(job_id)
    if to not in TRANSITIONS.get(cur["status"], ()):
        raise ValueError(f"invalid transition {cur['status']} → {to}")
    conn.execute("UPDATE jobs SET status=?, failure=?, updated_at=? WHERE id=?",
                 (to, failure, int(time.time()), job_id))
    conn.commit()
    emit(conn, job_id, "status", {"to": to, "failure": failure})


def eligible_workers(conn: sqlite3.Connection, modality: str, need_vram: int) -> list[dict]:
    """Workers with the capability and enough declared memory (minus running load)."""
    out = []
    for w in conn.execute("SELECT * FROM workers WHERE status='active'").fetchall():
        caps = json.loads(w["capabilities"] or "[]")
        if modality not in caps:
            continue
        running = conn.execute("SELECT COUNT(*) FROM jobs WHERE worker_id=? AND status='running'",
                               (w["id"],)).fetchone()[0]
        if running >= max(1, int(os.getenv("MAX_JOBS_PER_WORKER", "1"))):
            continue
        # Each running job is assumed to hold an equal share; simple, documented.
        free = w["vram_mb"] - running * max(1, need_vram)
        if free >= need_vram:
            out.append({**dict(w), "running": running, "free": free})
    out.sort(key=lambda w: (w["running"], -w["free"]))
    return out


def _monitor(db_path: str, job_id: str, timeout: int, base_dir: str, ffmpeg: str) -> None:
    import sqlite3 as _s

    conn = _s.connect(db_path)
    conn.row_factory = _s.Row
    work_root = os.path.join(os.path.dirname(db_path), "job-temp")
    os.makedirs(work_root, exist_ok=True)
    wd = tempfile.mkdtemp(prefix="job-", dir=work_root)
    child = None
    def stop_child():
        if child is None or child.poll() is not None: return
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(child.pid), "/T", "/F"], capture_output=True, timeout=15)
        else:
            import signal
            os.killpg(child.pid, signal.SIGKILL)
        child.wait(timeout=15)
    try:
        job = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        body = json.loads(job["spec"] or "{}")
        pinned_model = body.get("model")
        model_params = pinned_model.get("params", {}) if pinned_model else {}
        execution_params = {**body.get("params", {})}
        if "repository" in model_params:
            execution_params["repository"] = model_params["repository"]
        else:
            execution_params.pop("repository", None)
        child_spec = {"modality": job["modality"], "prompt": body.get("prompt", ""),
                      "seed": job["seed"], "params": execution_params, "ffmpeg": ffmpeg, "postprocess": execution_params.pop("_postprocess", [])}
        with open(os.path.join(wd, "spec.json"), "w") as f:
            json.dump(child_spec, f)
        api_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        child = subprocess.Popen([sys.executable, "-m", "app.adapter_run",
                                  os.path.join(wd, "spec.json"), wd],
                                 cwd=api_root,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 start_new_session=os.name != "nt", creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0)
        start, last_size = time.time(), 0
        while True:
            if time.time() - start > timeout:
                stop_child()
                transition(conn, job_id, "failed", f"timeout after {timeout}s")
                return
            st = conn.execute("SELECT status FROM jobs WHERE id=?", (job_id,)).fetchone()["status"]
            if st == "cancelled":
                stop_child()
                try:
                    child.wait(timeout=5)
                except Exception:
                    stop_child()
                emit(conn, job_id, "cancelled", {"note": "worker terminated safely"})
                return
            try:
                with open(os.path.join(wd, "progress.jsonl")) as f:
                    lines = f.readlines()
                for line in lines[last_size:]:
                    try:
                        p = json.loads(line)
                        emit(conn, job_id, "progress", p)
                    except Exception:
                        pass
                last_size = len(lines)
            except FileNotFoundError:
                pass
            rc = child.poll()
            if rc is not None:
                res = {}
                try:
                    res = json.load(open(os.path.join(wd, "result.json")))
                except Exception:
                    pass
                if rc == 0 and os.path.exists(os.path.join(wd, "out.bin")):
                    with open(os.path.join(wd, "out.bin"), "rb") as f:
                        data = f.read()
                    finish_success(conn, job_id, data, res.get("mime", "application/octet-stream"),
                                   job["modality"], base_dir)
                else:
                    transition(conn, job_id, "failed", res.get("error", f"worker exit {rc}"))
                return
            time.sleep(0.2)
    finally:
        stop_child()
        conn.execute("UPDATE jobs SET worker_id='' WHERE id=?", (job_id,))
        conn.commit()
        shutil.rmtree(wd, ignore_errors=True)
        conn.close()


def finish_success(conn, job_id: str, data: bytes, mime: str, modality: str, base_dir: str) -> None:
    from . import assets as _a

    # Server-side media verification (real checks, not trust in the worker):
    # PNG via Pillow, WAV via wave header, MP4 via ffprobe.
    verify_note = _verify_bytes(data, mime)
    if verify_note is not None:
        transition(conn, job_id, "failed", verify_note)
        return
    try:
        rec = _a.store_asset(conn, base_dir, data, mime, modality,
                             {"job_id": job_id, "adapter": os.getenv("MEDIA_BACKEND", "demo"), "at": int(time.time())})
    except ValueError as e:
        transition(conn, job_id, "failed", str(e))
        return
    import secrets as _s

    oid = "out_" + _s.token_hex(6)
    import json as _j

    conn.execute("INSERT INTO outputs(id, job_id, modality, asset_id, spec, created_at) VALUES(?,?,?,?,?,?)",
                 (oid, job_id, modality, rec["id"],
                  _j.dumps({"verified_mime": mime, "bytes": len(data)}), int(time.time())))
    conn.commit()
    transition(conn, job_id, "succeeded")
