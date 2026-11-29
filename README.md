# OmniStudio — multimodal generative media workflow and job platform

Typed workflow DAGs → capability/VRAM-aware scheduling → isolated worker execution → content-addressed assets with signed expiring downloads → pinned benchmarks. Deterministic local adapters where no GPU exists; real FFmpeg for media conversion.

## Quick start

```bash
cd services/api
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
ADDR=:8092 .venv/bin/uvicorn app.main:app --port 8092
curl -s localhost:8092/healthz
```

First `POST /keys` bootstraps the owner (reveal-once). See `docs/STATUS.md` for scope and honest limits.
