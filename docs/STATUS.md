# OmniStudio — STATUS

> Sequential rule: 01-NexusAI, 02-Forge, 03-Sentinel, 04-Atlas, 05-Cortex RELEASED v0.6.0. 06-OmniStudio **ACTIVE**. 07-Pulse..10-Aegis BLOCKED until 06 sign-off.

## Current phase: Phase 5 CLOSED (2026-11-29) — guardrails, backup, hardening

- Rate limit (300 RPM, 429+Retry-After), body cap, security headers, CORS (Phase 1, re-verified).
- Secrets: reveal-once, hashed, names-only listing, error paths echo nothing (`test_secrets_never_leak`).
- Backup: `scripts/backup.sh` → WAL checkpoint → DB + assets → tgz + sha256 → restore-to-fresh verified (`BACKUP_OK`, 5 jobs, asset path resolves).
- Fixed live: manifest self-inclusion (excluded); `assets/assets` double-nesting (`_base_dir` now flat, `assets.py` owns the subdir); verified flat layout + restore path.
- Hardening: non-root alpine + ffmpeg Dockerfile, HEALTHCHECK, compose (api, volume), audit trail test.
- 16/16 pytest green.

- Server-side media verification: PNG via Pillow, WAV via wave header, MP4 via real ffprobe (codec streams), glTF JSON asset.version==2.0; failures → job `failed` with reason, never stored.
- Failure paths tested: missing FFmpeg binary → failed with "ffmpeg" detail; 2s timeout on 500-frame video → failed/timeout + allocation freed + workdir gone; cancel running → terminated + freed.
- Orphan workdir truth: kill -9 / process exit skips daemon `finally` → startup sweep removes `omni-job-*` orphans (tested: sweep + no-new-leak polling).
- Roles matrix: manage-only (models/workers/plugins/install/asset-delete), member write, viewer read-only (10 endpoints green, 403s correct).
- 14/14 pytest green.

- Benchmark: pinned model/seed/settings run (`POST /benchmarks`); wall time, output bytes, declared VRAM labeled "no NVML"; reproducibility proven (pinned rerun → byte-identical asset, CAS dedup).
- Plugins: versioned manifest, semver + api_version + allowlisted ports; `code`/remote fields → 422; duplicate version → 409; manage-only install.
- Retention: referenced outputs block asset delete (409); unreferenced deletable; policy in `GET /settings`.
- Outputs listing (`GET /outputs?job_id=`), `GET /settings`, `migrations/001_init.sql`, `packages/contracts/openapi.yaml` (v0.3.0).
- UI: +benchmarks/plugins/settings (8 pages); screenshots o-benchmarks/o-plugins (+settings taken); a11y 0 issues on all 8.
- Fixed: orphaned `assets` DDL outside SCHEMA string (bare SQL + stray quote broke import — caught by clean-checkout import, fixed, verified from clean pycache).
- 10/10 pytest green.

Slice E2E (unattended `scripts/demo.sh` → `DEMO_OK`, `docs/evidence/phase2-demo.log`):
model+worker → workflow validate (cycle rejected, port mismatch rejected, ComfyUI unsupported reported)
→ generate image → poll → progress events → signed download (real PNG) → same seed = same asset (CAS dedup, 1 asset)
→ cancel running 400-frame video → worker killed, allocation freed → idempotency-key dedup.
Video success path verified separately: 8 frames → real FFmpeg MP4, ffprobe duration 1.0s.

Web console (Next.js, accent #D946E9): studio/queue/models/fleet/assets — 4 screenshots with real data
(`docs/screenshots/o-*.png`), browser a11y audit 0 issues on all 5 pages.
Fixed during Phase 2: idem '' UNIQUE collision → NULL-able idem + migration; queue 405 was a stale server (endpoint added, process not restarted).

Spec: `06-omnistudio.md` (122 lines, authoritative).

## Environment (actual)

- Python 3.12 (`/opt/homebrew/bin/python3.12`), FastAPI 0.115.0/uvicorn/pydantic (venv + pins in Phase 1).
- **FFmpeg 9.0.2 + ffprobe present** — real media conversion path.
- No NVIDIA GPU (`nvidia-smi` absent, Apple M2) — no NVML/CUDA; devices declared from host memory, labeled.
- No torch/ComfyUI/Diffusers/MinIO binaries; redis-server binary exists but no server running (in-process runner first, Redis transport queued).
- Node v26.5.0 / npm — Next.js console.

## Scope cut (vertical slice first, <3 min, no paid creds)

1. Model registry: revision/checksum/modality/license/VRAM estimate; allowlisted install only (no downloads in slice — local demo models).
2. Workflow editor (API): typed ports, DAG validation (cycle + port-type rejection), versioned JSON, ComfyUI import with unsupported-node report.
3. Scheduler: capability + per-device memory match, atomic reservation, priority, bounded retries, cancel.
4. Worker runtime: isolated subprocess adapters, progress events, cancel, allocation cleanup.
5. Generation: **deterministic labeled adapters** — PNG (procedural, seeded), WAV (synth), MP4 (FFmpeg from frames — real), glTF (procedural JSON); ComfyUI/Diffusers queued.
6. Assets: content-addressed (sha256), thumbnails (FFmpeg/Pillow), signed expiring downloads, provenance, no executables.
7. Benchmark: pinned seed/settings run, wall time, reported VRAM labeled estimated (no NVML), failures recorded.
8. Plugins: versioned manifest, typed ports, allowlist, admin install, no browser code.

## Architecture (modular monolith first)

FastAPI `services/api` (routers per module, `core/` domain, `adapters/` for media backends), SQLite-WAL local, in-process scheduler + worker subprocesses (Redis/Celery transport queued). GPU devices = declared inventory (Apple Silicon unified memory reported, NVML absent labeled).

## Capability matrix (Phase 0)

| Capability | Status |
|---|---|
| Model registry + licenses | implement |
| Workflow DAG validation + ComfyUI import report | implement |
| Scheduler (capability/VRAM/priority/cancel) | implement |
| Worker subprocess + progress + cancel + cleanup | implement |
| PNG/WAV/gltF deterministic adapters (labeled) | implement |
| MP4 via real FFmpeg | implement (ffprobe-verified) |
| Assets CAS + signed expiring URLs | implement |
| Benchmark pinned runs | implement (VRAM estimated, labeled) |
| Plugins manifest + allowlist | implement |
| Real diffusion (ComfyUI/Diffusers/torch) | queued, no GPU/binaries |
| NVML per-device VRAM | queued, no NVIDIA |
| Redis/Celery/MinIO/Postgres | queued, typed interfaces |

## Next step

Phase 1: scaffold (FastAPI app, config, keys+roles, SQLite store, pytest, CI, Dockerfiles, base docs) with clean build+test.

## Phase 6 (2026-11-29) — benchmark + release v0.6.0

- `scripts/bench.py` N=30 → `docs/evidence/bench-omni.json`: validate p50 1.33/p95 1.59 ms; jobs p50 1.30 ms; settings p50 1.19 ms; generation 521–532 ms/job (poll granularity incl.); pinned benchmark 510 ms; 0 retries.
- Full demo re-run green (`docs/evidence/phase6-demo.log` DEMO_OK); backup re-verified.
- Docs completed: API/DATA_MODEL/DESIGN_SYSTEM/SRS/TEST_PLAN/RUNBOOK/THREAT_MODEL/BENCHMARKS/DEMO_SCRIPT/INTERVIEW/RELEASE_v0.6.0/RTM; README with screenshots.
- Closed the key-revocation gap found during doc review: GET /keys + DELETE /keys/{id} (last-key 409) + test.
- 17/17 pytest; tsc clean; next build ok; 7 screenshots; a11y 0 issues on all 8 pages.
- Release: commit + tag v0.6.0.

## AI + Motion pass (2026-12-01)
- AI provider: CV/AIprovider.md via scripts/ai_env.sh (AI_BASE_URL/AI_API_KEY/AI_MODEL, secret never in code). Live provider: Muse Spark 1.2 Contributor at https://api.meta.ai/v1; stub fallback labeled.
- MotionUI: 120-200ms ease-out utilities + prefers-reduced-motion support (web _product/product.css or native Motion.swift for 09-Aura).

## Worker fix (2026-12-01)
- `app/sched.py`: worker `Popen(cwd=services/api)`; previously cwd-dependent and failed (`worker exit 1`) when pytest ran from repo root. Verified from CV root: `19 passed`.

## Full-pass (2026-12-01) — backend/UI/bench, stub-safe
- Media stub test `tests/test_ai_stub.py` PASS: image/audio/model3d succeed procedurally with raw sockets blocked (live mesh/diffusers path untouched, recorded blocked-pending-key).
- Bench: `docs/evidence/bench-omni-2026-12-01.json` N=30 API p50 ~1ms; generation walls image 518.9ms / audio 514.3ms / video 1034.6ms / model3d 533.2ms, pinned 510ms (Apple M2, no NVML).
- Suite: 20 passed (venv, incl. new stub test; earlier cwd-dependent worker failures fixed via services/api cwd).
- MotionUI `om-*` + web build ok.
