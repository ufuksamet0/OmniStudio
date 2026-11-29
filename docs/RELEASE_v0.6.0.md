# Release v0.6.0 — OmniStudio (2026-11-29)

Typed media-generation job platform: DAG validation → capability/VRAM scheduling → isolated subprocess workers → verified assets → pinned benchmarks → allowlisted plugins. FastAPI + SQLite + Next.js; real FFmpeg; no GPU.

## Verify

- `cd services/api && .venv/bin/python -m pytest tests/ -q` → 16/16 (DAG, slice E2E, benchmark/plugin/retention, media verification, ffmpeg-missing/timeout/cancel, orphan sweep, roles, guardrails, secrets).
- `BASE_URL=… ATLAS_KEY=… bash scripts/demo.sh` → `DEMO_OK` (cycle rejected, dedup, cancel, idempotency, benchmark, plugin 422).
- `scripts/bench.py` N=30 → API p50 ~1.3 ms; generation ~520–530 ms/job; pinned benchmark 510 ms.
- `scripts/backup.sh` with `RESTORE_TEST=1` → `BACKUP_OK` (5 jobs, asset paths resolve).
- Web: `tsc` clean, `next build` ok, 7 real screenshots, a11y 0 issues on all 8 pages.

## Deploy

Minimal: `cd services/api && .venv/bin/uvicorn app.main:app --port 8092` (+ FFmpeg on PATH). `infra/docker-compose.yml` (api, alpine+ffmpeg image, volume).

## Honest limits

Deterministic demo adapters (no diffusion); declared—not measured—VRAM; single node; sequential bench; no demo video (script + log instead).

## Case study / resume

Problem: small teams need reproducible media-generation workflows without GPU clusters. Architecture: FastAPI modular monolith, atomic scheduler, subprocess workers, CAS assets, pinned benchmarks. Tradeoffs: determinism over realism (provability), in-process scheduling over Celery (measured need absent), SQLite over Postgres (single node). Results: measured above. Limits as stated.
Resume bullet: "Built multimodal generation job platform (Python/FastAPI + Next.js): typed DAG validation, VRAM-aware scheduler, isolated workers with cancel, CAS assets + signed URLs, pinned benchmarks; verified by live E2E + 16-test suite (real FFmpeg, zero leaked workdirs)."
