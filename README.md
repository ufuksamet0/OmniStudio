# OmniStudio — multimodal generative media workflow and job platform

Typed workflow DAGs → capability/VRAM-aware scheduling → isolated subprocess execution → verified, content-addressed assets → pinned benchmarks. Deterministic local adapters where no GPU exists; **real FFmpeg** for media conversion.

![Studio](docs/screenshots/o-studio.png)
![Queue](docs/screenshots/o-queue.png)

## Quick start (<3 min)

```bash
cd services/api
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
DATA_DIR=/tmp/om-data .venv/bin/python -m uvicorn app.main:app --port 8092
# new terminal:
KEY=$(curl -sf -X POST localhost:8092/keys -d '{"name":"demo"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['api_key'])")
BASE_URL=http://localhost:8092 ATLAS_KEY="$KEY" bash /Users/ufuksamet/Desktop/CV/06-OmniStudio/scripts/demo.sh  # DEMO_OK
# web console:
cd apps/web && NEXT_PUBLIC_API=http://localhost:8092 npx next start -p 3000
```

Demo: model+worker → DAG validate (cycle rejected) → image job → progress → signed PNG download → dedup → video cancel → idempotency → benchmark → plugin (evil rejected).
Evidence: `docs/evidence/phase6-demo.log`, `bench-omni.json`, `omni-backup.tgz`; screenshots `docs/screenshots/o-*.png`; docs `DEMO_SCRIPT.md`, `INTERVIEW.md`, `RELEASE_v0.6.0.md`, `BENCHMARKS.md`.

## Roles

owner/admin: manage; member: write; viewer: read. First POST /keys bootstraps owner (reveal-once, hashed); DELETE /keys/{id} revokes (last-key protected).

## Profiles

- Minimal: SQLite-WAL + in-process scheduler + subprocess workers + local CAS dir.
- Advanced: `infra/docker-compose.yml` (api + volume). Redis/Celery/MinIO/Postgres = queued behind typed seams.

## Honest limits

Deterministic demo adapters (prompt steers hash-derived pixels — labeled, not diffusion); VRAM declared, never measured (no NVML); single node; sequential bench; no demo video (script + log instead).
